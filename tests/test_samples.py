"""Every sample email must get the answer that samples/list.csv says."""

import csv
import re
import unittest
from html.parser import HTMLParser
from pathlib import Path

from checker import headers, judge, report
from tests.measure import build

SAMPLES = Path(__file__).resolve().parent.parent / "samples"
KNOWN = ["northbank.example"]  # the bank of the made-up person who got these emails


def check(name):
    with open(SAMPLES / name, "rb") as file:
        return judge.read(headers.load(file), known=KNOWN)


def rows():
    with open(SAMPLES / "list.csv", encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.attributes = set(), set()

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag)
        self.attributes |= {name for name, _ in attrs}


class Samples(unittest.TestCase):
    def test_answers(self):
        for row in rows():
            with self.subTest(row["file"]):
                self.assertEqual(check(row["file"]).answer, row["answer"])

    def test_the_results_page_is_up_to_date(self):
        saved = (SAMPLES.parent / "results" / "results.md").read_text(encoding="utf-8")
        self.assertEqual(saved, build(), "run: python tests/measure.py")

    def test_the_list_is_complete(self):
        self.assertEqual({r["file"] for r in rows()}, {p.name for p in SAMPLES.glob("*.eml")})

    def test_only_made_up_names(self):
        """No real address may slip in: only names and numbers that are reserved for examples."""
        servers = r"(google\.com|outlook\.com|office365\.com|exchangelabs\.com)$"
        for path in SAMPLES.glob("*.eml"):
            text = path.read_bytes().decode("latin-1")
            for domain in re.findall(r"@([\w.-]+\.[a-z]+)", text):
                self.assertRegex(domain, r"\.(example|test|invalid)$", path.name)
            for name in re.findall(r"\b(?:[\w-]+\.)+(?:com|net|org|sg|io)\b", text):
                self.assertRegex(name, servers, path.name)
        for path in Path(__file__).parent.glob("*.py"):  # somebody could own such a mailbox
            self.assertNotRegex(path.read_text(encoding="utf-8"), r"\w@(gmail|outlook|hotmail|yahoo|icloud)\.", path.name)

    def test_pages_hold_nothing_from_the_email(self):
        allowed = set("html head meta title style body p h1 h2 h3 b dl dt dd ul li article em "
                      "details summary pre table tr th td".split())
        for row in rows():
            with self.subTest(row["file"]):
                html = report.as_html(check(row["file"]))
                page = Page()
                page.feed(html)
                self.assertLessEqual(page.tags, allowed)
                self.assertLessEqual(page.attributes, {"lang", "charset", "http-equiv", "content", "name", "class"})
                self.assertIn("default-src 'none'", html.replace("&#x27;", "'"))

    def test_text_has_no_control_codes(self):
        for row in rows():
            with self.subTest(row["file"]):
                text = report.as_text(check(row["file"]))
                self.assertNotRegex(text, "[\x00-\x09\x0b-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e]")


if __name__ == "__main__":
    unittest.main()
