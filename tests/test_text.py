"""Links, files and names in the text."""

import base64
import time
import unittest

from checker import judge, text

TOP = "From: Jo <jo@shop.example>\nSubject: Hi\n"


def page(html, more=""):
    return f"{TOP}Content-Type: text/html; charset=utf-8\n{more}\n{html}".encode()


def titles(data, **options):
    return [f.title for f in judge.read(data, **options).findings if f.strength in ("strong", "weak")]


class Links(unittest.TestCase):
    def test_where_a_link_really_goes(self):
        for url, host in {
            "https://a.example/x": "a.example",
            "HTTPS:\\\\a.example\\x": "a.example",
            "https:a.example": "a.example",
            "ht\ntps://a.exa\tmple/": "a.example",
            "https://a.example:8443/": "a.example",
            "https://northbank.example@evil.example/": "evil.example",
            "https://northbank.example%2Fx@evil.example": "evil.example",
            "https://a.example/@northbank.example": "a.example",
            "https://a.example?x=@northbank.example": "a.example",
            "https://eur01.safelinks.protection.outlook.com/?url=https%3A%2F%2Fa.example%2Fb&data=1": "a.example",
            "https://urldefense.com/v3/__https://a.example/b__;!!x": "a.example",
            "https://urldefense.proofpoint.com/v2/url?u=https-3A__a.example_b&d=x": "a.example",
            "https://www.google.com/url?sa=t&q=https%3A%2F%2Fa.example": "a.example",
        }.items():
            with self.subTest(url):
                self.assertEqual(text.open_up(url).host, host)
        for url in ("mailto:a@b.example", "javascript:alert(1)", "", "https://", "//a.example"):
            with self.subTest(url):
                self.assertIsNone(text.open_up(url))

    def test_a_name_in_front_of_the_real_place(self):
        self.assertEqual(titles(page('<a href="https://paypal.com@evil.example/x">Log in</a>')),
                         ["A link hides where it goes"])
        self.assertEqual(judge.read(page('<a href="https://paypal.com@evil.example">x</a>')).answer, "fake")

    def test_bare_numbers(self):
        for host, bad in {"203.0.113.9": True, "3405803785": True, "0xCB007109": True, "192.168.1.1": False,
                          "127.0.0.1": False, "1.example": False}.items():
            with self.subTest(host):
                self.assertEqual("A link goes to a bare number" in titles(page(f'<a href="http://{host}/">x</a>')), bad)

    def test_label_of_a_known_company(self):
        self.assertIn("A link shows paypal.com, but goes somewhere else",
                      titles(page('<a href="https://x.example/">www.<b>paypal</b>.com/login</a>')))
        self.assertEqual(titles(page('<a href="https://www.paypal.com/x">www.paypal.com</a>')), [])
        self.assertEqual(titles(page('<a href="https://x.example/">www.linkedin.com</a>')), [])  # in every newsletter
        self.assertIn("A link goes to a look-alike of paypal.com", titles(page('<a href="https://paypa1.com/">x</a>')))

    def test_free_places(self):
        self.assertIn("A link goes to a place where anyone can open a page",
                      titles(page('<a href="https://login-x.web.app/">x</a>')))
        for host in ("web.app", "shop.example", "project.github.io"):
            self.assertEqual(titles(page(f'<a href="https://{host}/">x</a>')), [])

    def test_random_letters(self):
        noise = "aB3" * 25
        self.assertEqual(titles(page(f"<p>{noise}</p>Hello")), ["The text begins with random letters"])
        self.assertEqual(titles(page(f"<style>{noise}</style><a href='https://a.example/{noise}'>x</a>")), [])
        self.assertEqual(titles(page("0123456789abcdef" * 6)), [])  # a checksum


class Files(unittest.TestCase):
    def file(self, name, inside="x"):
        return (f'{TOP}Content-Type: multipart/mixed; boundary="b"\n\n--b\nContent-Type: text/plain\n\nHello\n--b\n'
                f'Content-Type: application/octet-stream\nContent-Disposition: attachment; {name}\n\n{inside}\n--b--\n').encode()

    def test_names(self):
        for name, title in {
            'filename="invoice.pdf.exe"': "A file in it is a program",
            "filename=invoice.js": "A file in it is a program",
            "filename*=utf-8''invoice%2Eexe": "A file in it is a program",
            "filename*0=invo; filename*1=ice.scr": "A file in it is a program",
            'filename="=?utf-8?b?aW52b2ljZS5leGU=?="': "A file in it is a program",
            'filename="invoice.exe. "': "A file in it is a program",
            'filename="scan.html"': "A file in it can hide something",
        }.items():
            with self.subTest(name):
                self.assertEqual(titles(self.file(name)), [title])
        for name in ('filename="invoice.pdf"', 'filename="exe.pdf"', 'filename="photo.jpg"'):
            with self.subTest(name):
                self.assertEqual(titles(self.file(name)), [])

    def test_the_email_inside(self):
        inner = "From: Bank <a@evil.example>\nSubject: Inner\n\nPay now"
        for way, content in (("7bit", inner), ("base64", base64.b64encode(inner.encode()).decode())):
            data = (f'{TOP}Content-Type: multipart/mixed; boundary=b\n\n--b\nContent-Type: message/rfc822\n'
                    f"Content-Transfer-Encoding: {way}\n\n{content}\n--b--\n").encode()
            with self.subTest(way):
                body = text.read(data)
                self.assertEqual(judge.read(body.inside[0]).sender, "a@evil.example")
                self.assertNotIn("Pay now", body.text)
                self.assertIn("Another email is attached", [f.title for f in judge.read(data).findings])


class CompanyNames(unittest.TestCase):
    def test_only_the_whole_name_counts(self):
        for name, hit in {"Lidl": True, "Lidl Kundenservice": True, "Ihr LIDL Team": True, "Deutsche Bank": True,
                          "Max Lidl": False, "Kundenservice": False, "Jo Smith": False}.items():
            with self.subTest(name):
                data = f"From: {name} <x@random.example>\n\nHi".encode()
                self.assertEqual(any("calls itself" in t for t in titles(data)), hit)

    def test_the_company_itself(self):
        for address in ("news@lidl.de", "news@lidl.com", "news@mail.lidl-shop.example"):
            with self.subTest(address):
                self.assertEqual(titles(f"From: Lidl <{address}>\n\nHi".encode()), [])


class EarlierEmail(unittest.TestCase):
    def email(self, zone="+0100", program="Mozilla Thunderbird", more="", sender="jo@shop.example"):
        return f"From: {sender}\nDate: Mon, 7 Dec 2026 10:00:00 {zone}\nX-Mailer: {program}\n{more}\nHi".encode()

    def changed(self, new, old=None):
        before = judge.parse(old or self.email())
        return "It was written in another way than the earlier email" in titles(new, before=before)

    def test_habits(self):
        self.assertFalse(self.changed(self.email()))
        self.assertFalse(self.changed(self.email("+0200")))  # summer time
        self.assertFalse(self.changed(self.email("-0800")))  # a journey
        self.assertTrue(self.changed(self.email("-0800", "Roundcube Webmail")))
        self.assertTrue(self.changed(self.email("-0800", more="Reply-To: jo@freemail.example\n")))
        self.assertFalse(self.changed(self.email("-0800", "Roundcube Webmail"), self.email(sender="x@y.example")))


class Slow(unittest.TestCase):
    def test_nothing_takes_long(self):
        size = 1_500_000
        for piece in ("<", "<a ", "<a href=", "<a href=x>", '<a href="https://a.example">', "<style>", "<form ", "</a", "&#", "&amp;",
                      "https://a.example ", "https://", "-", "--b\n", "\n--b", " ", "\n", "aB3", "A\u200b", "\u200b", "@", "=", "=3D",
                      "- ", "\u0130<style>"):
            text_ = piece * (size // len(piece))
            for top in (f"{TOP}Content-Type: text/html\n\n", f"{TOP}Content-Type: multipart/mixed; boundary=b\n\n",
                        f"{TOP}Content-Transfer-Encoding: quoted-printable\n\n"):
                start = time.perf_counter()
                judge.read((top + text_).encode())
                self.assertLess(time.perf_counter() - start, 5, (piece, top))

    def test_deep_nesting(self):
        data = TOP + "".join(f"Content-Type: multipart/mixed; boundary=b{i}\n\n--b{i}\n" for i in range(3000)) + "\nhi"
        judge.read(data.encode())


if __name__ == "__main__":
    unittest.main()
