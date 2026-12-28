"""The page: its emails, its answers, and that it can't send or run anything."""

import json
import re
import sys
import unittest
from html.parser import HTMLParser
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "page"))

import answer  # noqa: E402

PAGE, EMAILS = HERE / "page", HERE / "page" / "emails"
CONTACTS = (EMAILS / "contacts.txt").read_text(encoding="utf-8")
GAME = json.loads((PAGE / "game.json").read_text(encoding="utf-8"))
FITS = {"fake": {"fake"}, "real": {"clear"}, "nobody": {"careful"}}


def check(data, **more):
    return json.loads(answer.check(data, **more))


class Tags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.found, self.text = [], ""

    def handle_starttag(self, tag, attrs):
        self.found.append((tag, dict(attrs)))


class Game(unittest.TestCase):
    def test_the_checker_agrees_with_the_game(self):
        for item in GAME:
            with self.subTest(item["file"]):
                result = check((EMAILS / f"{item['file']}.eml").read_bytes(), contacts=CONTACTS)
                self.assertIn(result["answer"], FITS[item["truth"]])

    def test_every_email_is_in_the_game(self):
        self.assertEqual({item["file"] for item in GAME}, {path.stem for path in EMAILS.glob("*.eml")})
        for item in GAME:
            self.assertEqual(set(item), {"file", "truth", "look", "why"})

    def test_only_made_up_names(self):
        for path in [*EMAILS.iterdir(), PAGE / "game.json", PAGE / "index.html", PAGE / "app.js"]:
            text = path.read_text(encoding="utf-8")
            for domain in re.findall(r"[\w.-]*@([\w.-]+\.[a-z]+)", text) + re.findall(r"https?://([\w.-]+\.[a-z]+)", text):
                self.assertRegex(domain, r"(\.(example|test)|^(github\.com|pyodide\.org|www\.w3\.org))$", path.name)


class Answers(unittest.TestCase):
    def test_lines_and_their_owner(self):
        result = check((EMAILS / "09-locked.eml").read_bytes(), contacts=CONTACTS)
        owners = [line["yours"] for line in result["lines"]]
        self.assertEqual(owners, sorted(owners, reverse=True))  # yours on top, then the others
        checks = [line for line in result["lines"] if line["name"] == "Authentication-Results"]
        self.assertEqual([line["yours"] for line in checks], [True, False])
        self.assertIn("dmarc=pass", checks[1]["value"])  # the scammer's own line
        self.assertFalse(next(line for line in result["lines"] if line["name"] == "From")["yours"])

    def test_every_sample_works(self):
        for path in (HERE / "samples").glob("*.eml"):
            with self.subTest(path.name):
                result = check(path.read_bytes())
                self.assertIn(result["answer"], {"fake", "careful", "unknown", "clear"})
                for line in result["lines"]:
                    self.assertNotRegex(line["name"] + line["value"], "[\x00-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e]")
                    self.assertTrue(all(place < len(result["findings"]) for place in line["findings"]))
                self.assertNotRegex(json.dumps(result), r"--(inside|contacts|online|known|before)")

    def test_what_is_no_email(self):
        for data in (b"", b"   ", b"Please pay today. Anna", bytes(range(256)) * 20, b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"x" * 900):
            with self.subTest(data[:20]):
                self.assertTrue(check(data)["problem"])
        self.assertIn("no email attached", check(b"From: a@shop.example\n\nhi", inside=True)["problem"])

    def test_the_email_inside(self):
        data = (b"From: a@harbour.example\nMIME-Version: 1.0\nContent-Type: multipart/mixed; boundary=cut\n\n--cut\n"
                b"Content-Type: message/rfc822\n\nFrom: Northbank <help@n0rthbank.example>\nSubject: Inner\n\nx\n--cut--\n")
        self.assertTrue(check(data)["inside"])
        result = check(data, contacts="northbank.example", inside=True)
        self.assertEqual((result["subject"], result["answer"]), ("Inner", "fake"))


class Safe(unittest.TestCase):
    def test_the_page_can_send_nothing(self):
        page = Tags()
        page.feed((PAGE / "index.html").read_text(encoding="utf-8"))
        rule = next(a["content"] for _, a in page.found if a.get("http-equiv") == "Content-Security-Policy")
        rules = dict(part.strip().split(" ", 1) for part in rule.split(";"))
        self.assertEqual(rules["default-src"], "'none'")
        self.assertEqual(rules["connect-src"], "'self'")
        self.assertEqual(rules["form-action"], "'none'")
        self.assertNotRegex(rule, r"unsafe-inline|'unsafe-eval'|https?:|\*")
        place = [tag for tag, _ in page.found].index
        self.assertLess(place("meta"), place("script"))
        for tag, attributes in page.found:
            self.assertFalse([name for name in attributes if name.startswith("on") or name == "style"], tag)
            if tag in ("script", "link", "img"):
                self.assertNotRegex(attributes.get("src") or attributes.get("href"), r"^(https?:)?//")

    def test_the_worker_follows_the_rules_of_the_page(self):
        """A worker that starts from a normal address doesn't. One from a blob does."""
        script = (PAGE / "app.js").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r"new Worker\((\w+)", script), ["address"])
        self.assertIn("const address = URL.createObjectURL(code)", script)

    def test_emails_are_only_shown_as_text(self):
        for name in ("app.js", "worker.js"):
            script = (PAGE / name).read_text(encoding="utf-8")
            self.assertNotRegex(script, r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\(|new Function|srcdoc")
            self.assertNotRegex(script, r"localStorage|sessionStorage|indexedDB|cookie")


if __name__ == "__main__":
    unittest.main()
