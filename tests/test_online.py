"""The checks that need --online, with a made-up internet. No test opens a connection."""

import base64
import hashlib
import json
import random
import re
import unittest

from checker import judge, signature
from checker.online import MAX_QUESTIONS, Online, written
from tests.rfc8463 import EMAIL, KEYS

STRANGER = "Received: from x.example (x.example [203.0.113.9]) by mx.harbour.example; Mon, 7 Dec 2026 10:00:00 +0000\n"


# --- a small signing machine, with a new key in every run ---------------------------

def _prime(dice, bits):
    while True:
        n = dice.getrandbits(bits) | 1 | 3 << bits - 2
        if all(n % p for p in (3, 5, 7, 11, 13, 17, 19, 23, 29, 31)) and n % 65537 != 1 \
                and all(pow(a, n - 1, n) == 1 for a in (2, 3, 5, 7)):
            return n


def make_key(bits=1024):
    dice = random.Random(8463)
    p, q = _prime(dice, bits // 2), _prime(dice, bits // 2)
    return p * q, pow(65537, -1, (p - 1) * (q - 1))


def _der(kind, inside):
    size = len(inside)
    length = bytes([size]) if size < 128 else bytes([0x82]) + size.to_bytes(2, "big")
    return bytes([kind]) + length + inside


def record(key):
    number = lambda n: _der(2, n.to_bytes(n.bit_length() // 8 + 1, "big"))
    inside = _der(0x30, number(key[0]) + number(65537))
    whole = _der(0x30, _der(0x30, bytes.fromhex("06092a864886f70d0101010500")) + _der(3, b"\0" + inside))
    return "v=DKIM1; k=rsa; p=" + base64.b64encode(whole).decode()


def sign(email, key, domain="shop.example", lines="from:subject", more="", covered=None):
    data = email.replace("\n", "\r\n").encode()
    body = signature._body(data.partition(b"\r\n\r\n")[2], "relaxed")[:covered]
    head = (f"DKIM-Signature: v=1; a=rsa-sha256; c=relaxed/relaxed; d={domain}; s=k1; h={lines};{more} "
            f"bh={base64.b64encode(hashlib.sha256(body).digest()).decode()}; b=")
    top = {f.partition(b":")[0].lower(): f + b"\r\n" for f in data.partition(b"\r\n\r\n")[0].split(b"\r\n")}
    message = b"".join(signature._relaxed(top[n.encode()]) for n in lines.split(":") if n.encode() in top)
    message += signature._relaxed(head.encode() + b"\r\n")[:-2]
    size = (key[0].bit_length() + 7) // 8
    tail = signature.SHA256_MARK + hashlib.sha256(message).digest()
    filled = b"\0\1" + b"\xff" * (size - len(tail) - 3) + b"\0" + tail
    signed = pow(int.from_bytes(filled, "big"), key[1], key[0]).to_bytes(size, "big")
    return head + base64.b64encode(signed).decode() + "\n" + email


KEY = make_key()
MAIL = "From: Jo <jo@shop.example>\nSubject: Hi\nDate: Mon, 7 Dec 2026 10:00:00 +0000\n\nHello  there\n\n\n"


class Internet:
    """Answers like the real services, from a small list."""

    def __init__(self, txt=None, mx=None, born=None, customers=None, broken=False):
        self.txt, self.mx, self.born, self.customers = txt or {}, mx or {}, born or {}, customers or {}
        self.broken, self.asked = broken, []

    def __call__(self, url):
        self.asked.append(url)
        if self.broken:
            return 0, None
        if url == "https://data.iana.org/rdap/dns.json":
            return 200, {"services": [[["example", "test"], ["http://old.test/", "https://rdap.test/"]]]}
        if hit := re.fullmatch(r"https://dns\.google/resolve\?name=([\w.-]+)&type=(TXT|MX)", url):
            found = (self.txt if hit[2] == "TXT" else self.mx).get(hit[1], [])
            return 200, {"Status": 0, "Answer": [{"type": 16 if hit[2] == "TXT" else 15, "data": f} for f in found]}
        if hit := re.fullmatch(r"https://rdap\.test/domain/([\w.-]+)", url):
            day = self.born.get(hit[1], "2001-02-03T00:00:00Z")
            return (200, {"events": [{"eventAction": "registration", "eventDate": day}]}) if day else (404, None)
        if hit := re.fullmatch(r"https://login\.microsoftonline\.com/([\w.-]+)/v2\.0/\.well-known/openid-configuration", url):
            number = self.customers.get(hit[1])
            return (200, {"issuer": f"https://login.microsoftonline.com/{number}/v2.0"}) if number else (400, None)
        raise AssertionError(f"asked a stranger: {url}")


def read(text, internet, **options):
    return judge.read(text.encode(), online=Online(internet), **options)


class Signatures(unittest.TestCase):
    def ask(self, name):
        return {"k1._domainkey.shop.example": [record(KEY)]}.get(name, [])

    def result(self, text, now=0, ask=None):
        return [s.result for s in signature.check(text.encode(), ask or self.ask, now)]

    def test_the_example_in_rfc_8463(self):
        """One Ed25519 and one RSA signature, made by the authors of the standard."""
        self.assertEqual([s.result for s in signature.check(EMAIL, lambda n: KEYS.get(n, []))], ["good", "good"])
        changed = EMAIL.replace(b"hungry", b"angry")
        self.assertEqual([s.result for s in signature.check(changed, lambda n: KEYS.get(n, []))], ["text", "text"])
        changed = EMAIL.replace(b"Is dinner", b"Was dinner")
        self.assertEqual([s.result for s in signature.check(changed, lambda n: KEYS.get(n, []))], ["changed", "changed"])

    def test_our_own_signatures(self):
        good = sign(MAIL, KEY)
        self.assertEqual(self.result(good), ["good"])
        self.assertEqual(self.result(good.replace("Hello  there", "Hello there")), ["good"])  # relaxed
        self.assertEqual(self.result(good.replace("Hello", "Hallo")), ["text"])
        self.assertEqual(self.result(good.replace("Subject: Hi", "Subject: Ho")), ["changed"])
        self.assertEqual(self.result(good, ask=lambda n: []), ["no key"])
        self.assertEqual(self.result(good, ask=lambda n: None), ["offline"])
        self.assertEqual(self.result(good, ask=lambda n: ["v=DKIM1; p="]), ["no key"])
        self.assertEqual(self.result(sign(MAIL, KEY, more=" x=1000;"), now=2000), ["expired"])
        self.assertEqual(self.result(sign(MAIL, KEY, more=" x=1000;"), now=500), ["good"])

    def test_tricks(self):
        self.assertEqual(self.result(sign(MAIL, KEY, more=" l=5;", covered=5)), ["part"])
        self.assertEqual(self.result(sign(MAIL, KEY, lines="subject")), ["broken"])  # the sender isn't covered
        self.assertEqual(self.result(sign(MAIL, KEY, more=" i=@other.example;")), ["broken"])
        self.assertEqual(self.result(sign(MAIL, KEY).replace("rsa-sha256", "rsa-sha1")), ["broken"])
        weak = make_key(768)
        self.assertEqual(self.result(sign(MAIL, weak), ask=lambda n: [record(weak)]), ["changed"])
        # A second From line on top isn't covered. The report warns about two sender lines.
        two = "From: Bank <a@northbank.example>\n" + sign(MAIL, KEY)
        self.assertNotEqual(read(two, Internet({"k1._domainkey.shop.example": [record(KEY)]})).answer, "clear")

    def test_what_the_report_says(self):
        internet = Internet({"k1._domainkey.shop.example": [f'"{record(KEY)[:200]}" "{record(KEY)[200:]}"']})
        self.assertEqual(judge.read(sign(MAIL, KEY).encode()).answer, "unknown")
        done = read(sign(MAIL, KEY), internet)
        self.assertEqual((done.answer, done.sure), ("clear", "Very sure"))
        self.assertEqual(read(sign(MAIL, KEY).replace("Hello", "Hallo"), internet).answer, "unknown")
        # A good signature from somebody else proves nothing about the sender.
        other = sign(MAIL.replace("jo@shop", "jo@northbank"), KEY)
        self.assertEqual(read(other, internet).answer, "unknown")

    def test_only_headers_prove_nothing(self):
        only = sign(MAIL, KEY).partition("\n\n")[0]
        self.assertEqual(read(only, Internet({"k1._domainkey.shop.example": [record(KEY)]})).answer, "unknown")


class Names(unittest.TestCase):
    def titles(self, internet, sender="jo@fresh.example", more="", text="Hi"):
        done = read(f"{STRANGER}From: Jo <{sender}>\n{more}\n{text}", internet)
        return [f.title for f in done.findings if f.strength in ("weak", "strong")]

    def test_age(self):
        self.assertEqual(self.titles(Internet(born={"fresh.example": "2026-12-01T08:00:00Z"})), ["The sender's name was new"])
        self.assertEqual(self.titles(Internet()), [])
        self.assertEqual(self.titles(Internet(born={"fresh.example": None})), ["The sender's name doesn't exist any more"])
        # Somebody else took the name long after this email. That says nothing about the sender.
        self.assertEqual(self.titles(Internet(born={"fresh.example": "2027-12-01"})), [])
        self.assertEqual(self.titles(Internet(born={"new.example": "2026-12-01"}), text="https://a.new.example/x"),
                         ["The name in a link was new"])

    def test_microsoft_accounts(self):
        text = ("Received: from a.outbound.protection.outlook.com (a.outbound.protection.outlook.com [203.0.113.9]) by "
                "mx.harbour.example; x\nAuthentication-Results: mx.harbour.example; dkim=pass "
                "header.d=oldname.onmicrosoft.com; dmarc=pass header.from=shop.example\nFrom: Jo <jo@shop.example>\n\nHi")
        a, b = "0" * 8 + "-1111-1111-1111-" + "1" * 12, "2" * 8 + "-1111-1111-1111-" + "1" * 12
        for customers, answer in (({}, "careful"), ({"shop.example": a, "oldname.onmicrosoft.com": a}, "clear"),
                                  ({"shop.example": a, "oldname.onmicrosoft.com": b}, "fake")):
            with self.subTest(answer):
                self.assertEqual(read(text, Internet(customers=customers)).answer, answer)

    def test_a_filter_in_front(self):
        text = ("Received: from mx1.pphosted.com (mx1.pphosted.com [203.0.113.7]) by mx.harbour.example; x\n"
                "Authentication-Results: mx.harbour.example; spf=fail smtp.mailfrom=shop.example; "
                "dmarc=fail (p=reject) header.from=shop.example\n"
                "Received: from mail.shop.example (mail.shop.example [203.0.113.9]) by mx1.pphosted.com; x\n"
                "Authentication-Results: mx1.pphosted.com; spf=pass smtp.mailfrom=shop.example; "
                "dmarc=pass header.from=shop.example\nDelivered-To: me@harbour.example\nFrom: Jo <jo@shop.example>\n\nHi")
        mine = Internet(mx={"harbour.example": ["10 mx1.pphosted.com."]})
        self.assertEqual(judge.read(text.encode()).answer, "careful")  # offline, it says how to go on
        self.assertEqual(read(text, mine).route.entry.ip, "203.0.113.9")
        self.assertEqual(read(text, Internet(mx={"harbour.example": ["10 mx.other.example."]})).answer, "careful")


class Privacy(unittest.TestCase):
    def test_only_names_leave_the_computer(self):
        internet = Internet()
        text = sign(MAIL.replace("Hello", "Secret words https://user:pw@a.link.example/path?token=123"), KEY)
        done = read(STRANGER + "To: me.private@harbour.example\n" + text, internet)
        asked = " ".join(internet.asked)
        for secret in ("Secret", "token", "path", "pw", "jo@", "private", "a.link", "203.0.113.9"):
            self.assertNotIn(secret, asked)
        self.assertEqual(set(done.asked), {"k1._domainkey.shop.example", "shop.example", "link.example"})
        self.assertIsNone(judge.read(text.encode()).asked)

    def test_strange_names_are_never_asked_about(self):
        for name in ("a.example/x", "a.example?x=1", "a example.test", "a.example#", "-a.example", "a..example", "localhost",
                     "10.0.0.1", "[::1]", "a@b.example", "a.example&type=A", "x" * 64 + ".example", ".".join(["a" * 60] * 5)):
            with self.subTest(name):
                self.assertEqual(written(name), "")
        self.assertEqual(written("Bücher.example"), "xn--bcher-kva.example")

    def test_limits(self):
        internet = Internet()
        links = " ".join(f"https://a{i}.example/" for i in range(200))
        read(f"{STRANGER}From: jo@shop.example\n\n{links}", internet)
        self.assertLessEqual(len(internet.asked), MAX_QUESTIONS)

    def test_no_answer(self):
        done = read(sign(STRANGER + MAIL, KEY), Internet(broken=True))
        self.assertEqual(done.answer, "unknown")
        self.assertIn("Not every question was answered", [f.title for f in done.findings])

    def test_strange_answers(self):
        for answer in (None, [], {}, "x", 5, {"Answer": 1}, {"Status": 0, "Answer": [{}]}, {"events": [{}]}, {"services": 5},
                       {"services": [[["example"], ["https://rdap.test/"]]], "Status": 0, "events": "x", "issuer": None}):
            with self.subTest(json.dumps(answer)):
                judge.read(sign(STRANGER + MAIL, KEY).encode(), online=Online(lambda url, a=answer: (200, a)))


if __name__ == "__main__":
    unittest.main()
