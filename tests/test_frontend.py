"""Static checks for the frontend. They do not run it: that needs a browser."""

import html.parser
import json
import pathlib
import re
import unittest

APP = pathlib.Path(__file__).resolve().parent.parent / "app/lampenladen_app"
STATIC = APP / "static"
SCRIPTS = "".join((STATIC / name).read_text() for name in ("store.js", "views.js", "app.js"))
MESSAGES = {lang: json.loads((STATIC / f"i18n/{lang}.json").read_text()) for lang in ("en", "de")}
VOID = {"input", "img", "br"}


class BalanceParser(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.open = []

    def handle_starttag(self, tag, attrs):
        if tag not in VOID:
            self.open.append(tag)

    def handle_startendtag(self, tag, attrs):
        pass

    def handle_endtag(self, tag):
        if not self.open or self.open.pop() != tag:
            raise ValueError(f"unexpected </{tag}>")


class FrontendTest(unittest.TestCase):
    def test_both_languages_have_the_same_texts(self):
        self.assertEqual(MESSAGES["en"].keys(), MESSAGES["de"].keys())
        self.assertTrue(all(value.strip() for texts in MESSAGES.values() for value in texts.values()))

    def test_used_texts_exist(self):
        used = set(re.findall(r"""\bt\(["']([\w.]+)["']\)""", SCRIPTS))
        used |= {"category." + c for c in ("all", "ceiling", "table", "floor", "desk", "outdoor")}
        self.assertGreater(len(used), 60)
        self.assertEqual(used - MESSAGES["en"].keys(), set())

    def test_every_api_error_is_translated(self):
        backend = "".join(path.read_text() for path in APP.glob("*.py"))
        codes = set(re.findall(r'ApiError\("(\w+)"', backend))
        codes |= {"invalid_" + name for name in re.findall(r'text_field\([^"]*"(\w+)"', backend)}
        self.assertEqual({"error." + c for c in codes} - MESSAGES["en"].keys(), set())

    def test_templates_are_balanced(self):
        templates = re.findall(r"template: `(.*?)`", SCRIPTS, re.S)
        self.assertGreater(len(templates), 14)
        for template in templates:
            parser = BalanceParser()
            parser.feed(template)
            self.assertEqual(parser.open, [], template[:80])

    def test_logout_is_last_in_header_and_only_when_logged_in(self):
        self.assertEqual(SCRIPTS.count('@click="logout"'), 1)
        header = re.search(r'<header class="top">.*?</header>', SCRIPTS, re.S).group()
        last = header[header.rindex("<button"):]
        self.assertIn('v-if="store.user"', last)
        self.assertRegex(last, r't\("login\.logout"\) }}</button>\s*</nav>\s*</header>$')

    def test_nothing_is_loaded_from_elsewhere(self):
        own = SCRIPTS + (STATIC / "index.html").read_text() + (STATIC / "style.css").read_text()
        self.assertEqual(re.findall(r"""(?:src|href)=["']https?:|url\(|@import""", own), [])
        self.assertNotIn("v-html", SCRIPTS)


if __name__ == "__main__":
    unittest.main()
