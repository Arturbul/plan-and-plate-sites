"""QA handoff checks. No email, Android device, real token or external network."""
from urllib.parse import quote, unquote

from check_site import reset_page

ADDRESS = "https://arturbul.github.io/plan-and-plate-sites/reset-password/"
ANDROID = "Mozilla/5.0 (Linux; Android 15) AppleWebKit/537.36 Chrome/131.0 Mobile Safari/537.36"
USER = "0193a1b2-7c3d-7e4f-8a5b-6c7d8e9f0a10"
PREFIX = "#userId=" + USER + "&token="
FRAGMENT = PREFIX + "a%2BSyntheticMarker%2Fc%3D"
SUFFIX = ("#Intent;scheme=planandplate;package=com.planandplate.app.qa;S.browser_fallback_url="
          + quote(ADDRESS + "#help", safe="") + ";end")


def exposed(value):
    return any(marker in unquote(value) for marker in (USER, "SyntheticMarker"))


def check_private(page):
    assert not any(exposed(value) for value in (page.content(), page.title(), page.url))
    assert page.evaluate("""() => history.state === null && localStorage.length === 0 &&
        sessionStorage.length === 0 && !document.cookie && document.documentElement.scrollWidth <= innerWidth""")
    assert not page.locator("form,input,textarea,a,iframe,object,embed,[src],[srcset],[ping]").count()


def check_reset(browser, output, contrast):
    for locale, width, android in (("pl-PL", 320, True), ("en-US", 412, True), ("pl-PL", 1440, False)):
        with browser.new_context(locale=locale, viewport={"width": width, "height": 720},
                                 user_agent=ANDROID if android else None, service_workers="block") as context:
            requests = []
            errors = []

            # Serve only the staged bytes under their real URL. No requests reach GitHub.
            def serve(route):
                request = route.request
                requests.append(request.url)
                if (request.method == "GET" and request.url in (ADDRESS, ADDRESS + "?extra=1")
                        and request.resource_type == "document" and not request.post_data):
                    route.fulfill(path=output / reset_page, content_type="text/html; charset=utf-8")
                else:
                    errors.append("Unexpected request")
                    route.abort()

            context.route("**/*", serve)
            page = context.new_page()
            page.set_default_timeout(5000)
            page.on("pageerror", lambda _: errors.append("Page error"))
            page.on("console", lambda m: errors.append("Sensitive console output") if exposed(m.text) else None)
            # Observe the outgoing URI at the browser boundary without an app or OS handler.
            session = context.new_cdp_session(page)
            session.send("Page.enable")
            navigations = []
            session.on("Page.frameRequestedNavigation", lambda event: navigations.append(event["url"]))

            def visit(fragment, path=ADDRESS):
                page.goto("about:blank")
                before = len(requests)
                assert page.goto(path + fragment).ok
                assert page.url == ADDRESS
                assert len(requests) == before + 1 and requests[-1] == path
                assert not errors and not navigations
                check_private(page)
                assert page.locator("h1").is_visible()
                assert page.locator("html").get_attribute("lang") == locale[:2]

            visit(FRAGMENT)
            launch = page.locator("#open")
            assert launch.is_visible() == android
            assert page.locator("#ready" if android else "#desktop").is_visible()
            assert page.locator("h1,p:visible,small,button:visible").evaluate_all(contrast) >= 4.5
            page.keyboard.press("Tab")
            assert page.locator("#language").evaluate("e => e.matches(':focus-visible')")
            page.keyboard.press("Enter")
            assert page.locator("html").get_attribute("lang") != locale[:2]
            assert page.locator("h1").inner_text() == ("Set a new password" if locale == "pl-PL" else "Ustaw nowe hasło")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            if android:
                launch.evaluate("element => element.click()")
                assert not navigations and launch.is_visible(), "No scripted dispatch"
                page.keyboard.press("Tab")
                assert launch.evaluate("e => e.matches(':focus-visible') && e.offsetHeight >= 44")
                if locale == "pl-PL":
                    page.keyboard.press("Enter")
                else:
                    launch.click()
                assert navigations == ["intent://reset-password" + FRAGMENT + SUFFIX]
                assert page.url == ADDRESS and page.locator("#help").is_visible()
                assert launch.is_hidden() and len(requests) == 1
                check_private(page)
                navigations.clear()
            assert page.reload().ok and launch.is_hidden() and page.locator("#missing").is_visible()
            assert len(requests) == 2 and not errors and not navigations
            if locale == "pl-PL" and android:
                visit("#help")
                assert page.locator("#help").is_visible() and launch.is_hidden()
                visit(FRAGMENT, ADDRESS + "?extra=1")
                assert page.locator("#missing").is_visible() and launch.is_hidden()
                invalid = (
                    "", "#token=abc", PREFIX, FRAGMENT.replace(USER, "wrong"),
                    FRAGMENT.replace(USER, "00000000-0000-0000-0000-000000000000"),
                    FRAGMENT + "&token=two", FRAGMENT + "&userId=" + USER,
                    PREFIX + "raw+/=", PREFIX + "x%252By", PREFIX + "x%3Bend",
                    PREFIX + "x%0D%0A", PREFIX + "x%3Dy", PREFIX + "x%3D%3D%3D",
                    PREFIX + "x#Intent;package=other;end", PREFIX + "x;end",
                    PREFIX + "a" * (2049 - len(PREFIX)),
                )
                for value in invalid:
                    visit(value)
                    assert launch.is_hidden() and page.locator("#missing").is_visible()
                visit(PREFIX + "a" * (2048 - len(PREFIX)))
                assert launch.is_visible()
                page.evaluate("location.hash = 'changed'")
                page.wait_for_function("!location.hash && document.getElementById('open').hidden")
                assert page.url == ADDRESS and not errors and not navigations
                page.evaluate("value => { location.hash = value; }", FRAGMENT)
                page.wait_for_function("!location.hash && !document.getElementById('open').hidden")
                assert page.url == ADDRESS and not errors and not navigations
                page.goto("about:blank")
                page.set_content(f'<iframe src="{ADDRESS}{FRAGMENT}"></iframe>')
                child = page.frame_locator("iframe")
                assert child.locator("#missing").is_visible() and child.locator("#open").is_hidden()
                assert not errors and navigations == [ADDRESS + FRAGMENT]
                print(f"Reset handoff: {len(invalid)} invalid fragments, query, length boundary and invalidation")
            print(f"Reset handoff: {locale}, width {width}, Android user agent {android}")
    with browser.new_context(java_script_enabled=False, service_workers="block") as context:
        page = context.new_page()
        page.set_default_timeout(5000)
        context.route("**/*", lambda route: route.fulfill(path=output / reset_page, content_type="text/html")
                      if route.request.url == ADDRESS else route.abort())
        assert page.goto(ADDRESS + FRAGMENT).ok
        assert page.locator("noscript p").count() == 2 and page.locator("#open").is_hidden()
        assert not exposed(page.content())
        print("Reset handoff: embedded page and disabled JavaScript cannot launch an app")
