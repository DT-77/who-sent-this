"""Input that is broken, huge or built to hang the tool."""

import io
import json
import random
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from checker import headers, judge, report

HERE = Path(__file__).resolve().parent.parent
SAMPLES = sorted((HERE / "samples").glob("*.eml"))


def everything(data):
    result = judge.read(headers.load(io.BytesIO(data)), known=["northbank.example"])
    report.as_html(result), report.as_text(result), json.loads(report.as_json(result))
    return result


class Hostile(unittest.TestCase):
    def test_damaged_emails(self):
        """Cuts, swaps and repeats pieces of the samples. Nothing may crash."""
        dice = random.Random(77)
        originals = [p.read_bytes() for p in SAMPLES]
        junk = [b"\x00", b"\xff\xfe", b"\r", b"\n", b"\n\t", b"=?utf-8?b?", b"?=", b"(", b")", b'"',
                b"<", b">", b"@", b";", b"=", b"\\", b"[", b"]", b"::", b"xn--", b"\xe2\x80\xae", b"9" * 30]
        for number in range(2500):
            data = bytearray(dice.choice(originals))
            for _ in range(dice.randint(1, 8)):
                at = dice.randrange(len(data) + 1)
                kind = dice.randrange(4)
                if kind == 0:
                    data[at:at + dice.randrange(60)] = b""
                elif kind == 1:
                    data[at:at] = dice.choice(junk) * dice.randint(1, 4)
                elif kind == 2:
                    data[at:at] = data[dice.randrange(len(data) + 1):][:200]
                elif data:
                    data[min(at, len(data) - 1)] = dice.randrange(256)
            try:
                everything(bytes(data))
            except headers.NotAnEmail:
                pass
            except Exception as error:
                self.fail(f"email {number}: {error!r}\n{bytes(data)!r}")

    def test_nothing_takes_long(self):
        pieces = ['"', "(", ")", "()", "<", "<>", "<a@b.test>", "a@", "@", ",", ";", ":", "=", "a=b;", ".", "a.", "-", " ", "\\",
                  "=?", "=?utf-8?q?a?= ", "\u202e", "\u0430", "xn--a.", "[1.1.1.1] ", "(1.1.1.1) ", "from ", "by ", "dkim=pass header.d=a.test; ", '";']
        for name in ("From", "Reply-To", "Received", "Authentication-Results", "List-Id", "Return-Path", "Date", "Subject"):
            for piece in pieces:
                text = f"{name}: " + (piece * (headers.MAX_VALUE // len(piece)))
                if name != "From":
                    text += "\nFrom: a@b.test"
                start = time.perf_counter()
                everything(text.encode())
                self.assertLess(time.perf_counter() - start, 2, f"{name}: {piece!r}")

    def test_many_lines(self):
        for line in ("Received: from a.test (a.test [10.0.0.1]) by b.test; Mon, 21 Dec 2026 09:00:00 +0000\n",
                     "Authentication-Results: b.test; dkim=pass header.d=a.test\n", "From: a@b.test\n", "To: a@b.test\n", "x\n", " x\n"):
            start = time.perf_counter()
            everything(b"From: a@b.test\n" + line.encode() * 200_000)
            self.assertLess(time.perf_counter() - start, 5, line)

    def test_only_the_top_is_read(self):
        got = everything(b"From: a@b.test\n\nFrom: c@d.test\nReply-To: e@f.test\n")
        self.assertEqual(len(got.findings), 1)
        stream = io.BytesIO(b"From: a@b.test\n\n" + b"x" * 5_000_000)
        headers.read(stream)
        self.assertLessEqual(stream.tell(), headers.MAX_BYTES + 1)

    def test_not_an_email(self):
        for data in (b"", b"\n\n", b"\xd0\xcf\x11\xe0\xa1\xb1", b"PK\x03\x04", b"hello there"):
            with self.assertRaises(headers.NotAnEmail):
                everything(data)

    def test_windows_encodings(self):
        for encoding in ("utf-8-sig", "utf-16", "cp1252"):
            self.assertEqual(everything("From: Zoë <a@b.test>\r\n\r\n".encode(encoding)).sender_name, "Zoë")


class Program(unittest.TestCase):
    def run_it(self, *args, **options):
        return subprocess.run([sys.executable, str(HERE / "who_sent_this.py"), *args],
                              capture_output=True, timeout=60, **options)

    def test_file_paste_page_and_json(self):
        sample = str(HERE / "samples" / "fake-01-bank.eml")
        self.assertIn(b"THIS SENDER LOOKS FAKE", self.run_it(sample).stdout)
        self.assertIn(b"THIS SENDER LOOKS FAKE", self.run_it(input=Path(sample).read_bytes()).stdout)
        self.assertEqual(json.loads(self.run_it("--json", sample).stdout)["answer"], "fake")
        with tempfile.TemporaryDirectory() as folder:
            page = Path(folder) / "page.html"
            self.run_it("--html", str(page), sample)
            self.assertIn("This sender looks fake", page.read_text(encoding="utf-8"))

    def test_mistakes_are_explained(self):
        for args, data in ((["missing.eml"], b""), ([], b"hello")):
            done = self.run_it(*args, input=data)
            self.assertEqual(done.returncode, 1)
            self.assertNotIn(b"Traceback", done.stderr)

    def test_it_never_goes_online(self):
        """Only online.py may import something that can open a connection, and only --online loads it."""
        code = ("import sys, runpy\nseen = []\n"
                "sys.addaudithook(lambda event, args: event.startswith(('socket.', 'urllib.')) and seen.append(event))\n"
                "sys.argv = ['x', sys.argv[1]]\n"
                "try: runpy.run_path('who_sent_this.py', run_name='__main__')\nexcept SystemExit: pass\n"
                "print('CONNECTED', seen, 'checker.online' in sys.modules)")
        done = subprocess.run([sys.executable, "-c", code, str(HERE / "samples" / "fake-01-bank.eml")],
                              capture_output=True, cwd=HERE, timeout=60)
        self.assertIn(b"CONNECTED [] False", done.stdout, done.stderr)
        for path in [HERE / "who_sent_this.py", *(HERE / "checker").glob("*.py")]:
            if path.name == "online.py":
                continue
            text = path.read_text(encoding="utf-8").replace("from urllib.parse import unquote", "")
            for word in ("socket", "urllib", "http.client", "requests", "smtplib", "imaplib", "ssl"):
                self.assertNotRegex(text, rf"(?m)^\s*(import|from) {word}\b", path.name)


if __name__ == "__main__":
    unittest.main()
