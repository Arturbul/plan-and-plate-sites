"""Test only the Pages artifact, under a project subpath on loopback."""
import argparse
import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from shutil import copytree
from statistics import median
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import sync_playwright

from check_site import pages, stage
from check_reset import check_reset


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


# This site uses solid backgrounds. Walk up through transparent ancestors.
CONTRAST = """elements => {
    function luminance(rgb) {
        const [r, g, b] = rgb.match(/\\d+/g).map(Number).map(n => n / 255)
            .map(c => c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
        return 0.2126*r + 0.7152*g + 0.0722*b;
    }
    function contrast(element) {
        let surface = element;
        while (getComputedStyle(surface).backgroundColor === 'rgba(0, 0, 0, 0)')
            surface = surface.parentElement;
        const text = luminance(getComputedStyle(element).color);
        const bg = luminance(getComputedStyle(surface).backgroundColor);
        return (Math.max(text, bg) + 0.05) / (Math.min(text, bg) + 0.05);
    }
    return Math.min(...elements.map(contrast));
}"""


def check_keyboard(page):
    controls = page.locator("a, summary")
    for index in range(controls.count()):
        page.keyboard.press("Tab")
        control = controls.nth(index)
        focused = control.evaluate("""e => e.matches(':focus-visible') &&
            parseFloat(getComputedStyle(e).outlineWidth) >= 2 &&
            e.getBoundingClientRect().bottom > 0 && e.getBoundingClientRect().top < innerHeight &&
            e.tagName
        """)
        assert focused, f"Missing visible Tab focus at control {index + 1}"
        if focused == "SUMMARY":
            page.keyboard.press("Enter")
            assert control.locator("xpath=../p").is_visible(), "FAQ answer did not open"
            page.keyboard.press("Space")
            assert not control.locator("xpath=../p").is_visible(), "FAQ answer did not close"


def check_mail(page, section, lang, recipients):
    links = page.locator("a[href^='mailto:']")
    expected = {"contact": 1, "privacy": 1, "delete-account": 2}.get(section, 0)
    assert links.count() == expected, "Unexpected number of contact links"
    for index in range(expected):
        link = links.nth(index)
        target = urlsplit(link.get_attribute("href"))
        assert link.is_visible() and "@" in target.path
        recipients.add(target.path)
        if index == 0:
            assert not target.query and target.path == link.inner_text()
        else:
            subject = "Usunięcie konta" if lang == "pl" else "Account deletion"
            assert parse_qs(target.query, keep_blank_values=True) == {
                "subject": [f"{subject} — Plan & Plate"]
            }
            assert page.locator("main ol li").count() >= 3, "Missing request steps"


def check_view(browser, base, width, height):
    urls = {base + path.as_posix().removesuffix("index.html") for path in pages}
    allowed = urls | {base + "style.css"}
    failed = []
    timings = []
    ratios = []
    recipients = set()

    def restrict(route):
        if route.request.method == "GET" and route.request.url in allowed:
            route.continue_()
        else:
            failed.append("unexpected request")
            route.abort()

    with browser.new_context(viewport={"width": width, "height": height},
                             service_workers="block") as context:
        context.route("**/*", restrict)
        page = context.new_page()
        page.on("pageerror", lambda _: failed.append("page error"))
        page.on("response", lambda r: failed.append(r.status) if not r.ok else None)
        page.set_default_timeout(5000)
        for path in pages:
            print(f"{width} × {height}  {path}", flush=True)
            url = base + path.as_posix().removesuffix("index.html")
            lang = "en" if path.parts[0] == "en" else "pl"
            other = "pl" if lang == "en" else "en"
            section = path.parts[1] if len(path.parts) == 3 else ""
            translated = base + other + "/" + (section + "/" if section else "")
            assert page.goto(url).ok
            timings.append(page.evaluate("performance.getEntriesByType('navigation')[0].loadEventEnd"))
            assert page.reload().ok and page.url == url
            assert page.locator("html").get_attribute("lang") == lang
            assert page.get_by_role("heading", level=1).is_visible()
            assert page.get_by_role("navigation").is_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "Overflow"
            navigation = page.locator("header a, footer a")
            assert navigation.evaluate_all(
                "els => els.every(e => e.offsetWidth >= 44 && e.offsetHeight >= 44)"
            ), "Small navigation target"
            assert navigation.evaluate_all(
                "els => els.every((e, i) => !i || e.offsetTop >= els[i - 1].offsetTop)"
            ), "Navigation moves backwards on Tab"
            local = {u for u in urls if u.startswith(base + lang + "/")}
            assert set(navigation.evaluate_all("els => els.map(e => e.href)")) == local | {translated}
            assert page.locator("a").evaluate_all(
                "(els, urls) => els.every(e => e.protocol === 'mailto:' || urls.includes(e.href))",
                list(local | {translated}),
            ), "Unexpected link destination"
            check_keyboard(page)
            if section == "help":
                assert page.locator("summary").count() >= 5
            check_mail(page, section, lang, recipients)
            ratios.append(page.locator("a, h1, h2, p, li, summary").evaluate_all(CONTRAST))
            if not section:
                for card in page.locator(".cards a, .cta").all():
                    card.hover()
                    ratios.append(page.locator(":hover:is(a)").evaluate_all(CONTRAST))
            assert min(ratios) >= 4.5, "Insufficient text contrast"

            switch = page.locator(f"a[hreflang='{other}'][lang='{other}']")
            assert switch.evaluate("e => e.href") == translated
            switch.click()
            assert page.url == translated and page.locator("html").get_attribute("lang") == other
            if section == "contact":
                link = page.locator("main a[href$='/delete-account/']")
                assert link.evaluate("e => e.href") == base + other + "/delete-account/"
                link.press("Enter")
                assert page.url == base + other + "/delete-account/"
            assert not failed, failed

    assert len(recipients) == 1, "Inconsistent recipients"
    print(f"{len(timings)} local loads, median {median(timings):.1f} ms, "
          f"max {max(timings):.1f} ms, minimum contrast {min(ratios):.2f}:1")


def main():
    if not __debug__:
        raise RuntimeError("Run without Python optimization so browser assertions are enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", action="store_true", help="Save checked files to a new _site/")
    args = parser.parse_args()
    with TemporaryDirectory() as root:
        output = Path(root) / "project"
        stage(output)
        handler = partial(QuietHandler, directory=root)
        with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server, sync_playwright() as pw:
            Thread(target=server.serve_forever, daemon=True).start()
            try:
                base = f"http://127.0.0.1:{server.server_port}/project/"
                with pw.chromium.launch(executable_path=os.getenv("CHROMIUM_EXECUTABLE")) as browser:
                    print(f"Chromium {browser.version}")
                    check_view(browser, base, 320, 640)
                    check_view(browser, base, 1440, 900)
                    check_reset(browser, output, CONTRAST)
            finally:
                server.shutdown()
        if args.stage:
            copytree(output, "_site")


if __name__ == "__main__":
    main()
