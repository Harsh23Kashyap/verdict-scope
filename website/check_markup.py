"""Check literal application bindings and font policy before replacing output."""

from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
import re


class Markup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.headings = 0
        self.fonts = set()

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        self.headings += tag == "h1"
        if tag == "link" and attrs.get("rel") == "preload":
            if attrs.get("as") == "font" and "crossorigin" in attrs:
                self.fonts.add(attrs.get("href"))


def check_page(page, script):
    parsed = Markup()
    parsed.feed(page)
    duplicates = [key for key, count in Counter(parsed.ids).items() if count > 1]
    if duplicates:
        raise ValueError("Duplicate IDs: " + ", ".join(duplicates))
    required = set(re.findall(r'(?<![\w$.])get\("([^"\n]+)"\)', script))
    missing = required - set(parsed.ids)
    if missing:
        raise ValueError("Missing application IDs: " + ", ".join(sorted(missing)))
    if parsed.headings != 1:
        raise ValueError("One main heading is required")
    faces = re.findall(r"@font-face\s*\{([^}]+)\}", page, re.S)
    if not faces or not all(
        re.search(r"font-display\s*:\s*optional\s*;", face) for face in faces
    ):
        raise ValueError("Page fonts must avoid a late swap")
    if (
        "fonts/instrument-sans/instrument-sans-normal-400-700-75-100-latin.woff2"
        not in parsed.fonts
    ):
        raise ValueError("The body/display face must be preloaded")
    return {
        "literal_application_bindings": len(required),
        "unique_ids": len(parsed.ids),
        "optional_font_faces": len(faces),
    }


def selftest(page, script):
    result = check_page(page, script)
    check_page(page, script + '\nnew URLSearchParams().get("not-an-ID");')
    for changed in (
        page.replace('id="theme-toggle"', 'data-removed-id="theme-toggle"', 1),
        page + '<span id="theme-toggle">Duplicate</span>',
        page.replace("font-display: optional;", "font-display: swap;", 1),
    ):
        try:
            check_page(changed, script)
        except ValueError:
            pass
        else:
            raise AssertionError("An application contract regression was not caught")
    return {**result, "corruption_fixtures_rejected": 3}


if __name__ == "__main__":
    import argparse
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args()
    web = Path(__file__).resolve().parent
    page = (web / "dist/index.html").read_text()
    script = (web / "app.js").read_text()
    print(json.dumps((selftest if args.selftest else check_page)(page, script), indent=2))
