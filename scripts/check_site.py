"""Build a clean Pages artifact and reject broken project-relative links."""
from html.parser import HTMLParser
from pathlib import Path
from shutil import copyfile
from urllib.parse import urlsplit


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.language = None
        self.links = []
        self.alternate = None

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag in {"base", "form", "input", "script", "iframe", "object", "embed"} or any(
            name.startswith("on") or name in {"src", "srcset", "ping", "action", "http-equiv"}
            for name in values
        ):
            raise ValueError(f"Unexpected active content on <{tag}>")
        if tag == "html":
            self.language = values.get("lang")
        if "href" in values:
            self.links.append(values["href"])
            if "hreflang" in values:
                self.alternate = values["href"]


sections = ("", "help", "delete-account", "privacy", "terms", "contact")
pages = [Path("index.html")] + [
    Path(lang, section, "index.html")
    for lang in ("pl", "en") for section in sections
]


def check_links(output, path):
    document = Links()
    document.feed((output / path).read_text(encoding="utf-8"))
    document.close()
    language = "en" if path.parts[0] == "en" else "pl"
    if document.language != language or not document.alternate:
        raise ValueError(f"Invalid language navigation: {path}")
    for href in document.links:
        url = urlsplit(href)
        if url.scheme == "mailto":
            continue
        if url.scheme or url.netloc or url.path.startswith("/"):
            raise ValueError(f"Expected project-relative link in {path}")
        target = (output / path.parent / url.path).resolve()
        if target.is_dir():
            target /= "index.html"
        if not target.is_relative_to(output) or not target.is_file():
            raise ValueError(f"Broken link in {path}")
        if href == document.alternate:
            other = "pl" if language == "en" else "en"
            expected = output / other / Path(*path.parts[1:-1]) / "index.html"
            if target != expected:
                raise ValueError(f"Incorrect translation in {path}")
    return sum(not link.startswith("mailto:") for link in document.links)


def stage(output):
    output.mkdir()
    for path in pages + [Path("style.css")]:
        if path.resolve() != Path.cwd() / path:
            raise ValueError(f"Unexpected symlink: {path}")
        (output / path).parent.mkdir(parents=True, exist_ok=True)
        copyfile(path, output / path)
    count = sum(check_links(output, path) for path in pages)
    print(f"Verified {count} internal links across {len(pages)} pages")


if __name__ == "__main__":
    stage(Path.cwd() / "_site")
