"""Can a sender make the tool believe a line that it wrote itself?"""

import unittest

from checker import headers, judge
from checker.servers import parse_hop, parse_results

FROM = "From: Bank <a@northbank.example>\n"
PASS = "dkim=pass header.d=northbank.example; dmarc=pass header.from=northbank.example\n"
FAIL = "spf=fail smtp.mailfrom=northbank.example; dmarc=fail (p=reject) header.from=northbank.example\n"
STRANGER = "from x.test (x.test [203.0.113.9])"


def check(text, **options):
    return judge.check(headers.parse(text.encode()), **options)


class ForgedLines(unittest.TestCase):
    def test_pass_from_the_sender_is_not_believed(self):
        places = {
            "under a Received line of the sender":
                f"Received: {STRANGER} by mx.harbour.example; x\n"
                f"Received: from northbank.example by mx.harbour.example; x\nAuthentication-Results: mx.harbour.example; {PASS}",
            "under another line of the sender":
                f"Received: {STRANGER} by mx.harbour.example; x\nSubject: hi\nAuthentication-Results: mx.harbour.example; {PASS}",
            "with another name":
                f"Received: {STRANGER} by mx.harbour.example; x\nAuthentication-Results: mx.other.example; {PASS}",
            "without a name":
                f"Received: {STRANGER} by mx.harbour.example; x\nAuthentication-Results: {PASS}",
            "with no Received line at all":
                f"Authentication-Results: mx.harbour.example; {PASS}",
            "under a made-up inside address":
                f"Received: {STRANGER} by mx.harbour.example; x\n"
                f"Received: from a ([10.0.0.1]) by mx.harbour.example; x\nAuthentication-Results: mx.harbour.example; {PASS}",
        }
        for where, lines in places.items():
            with self.subTest(where):
                self.assertNotEqual(check(lines + FROM).answer, "clear")

    def test_a_copy_under_the_real_result_changes_nothing(self):
        real = f"Received: {STRANGER} by mx.harbour.example; x\nAuthentication-Results: mx.harbour.example; {FAIL}"
        copy = f"Authentication-Results: mx.harbour.example; {PASS}"
        self.assertEqual(check(real + FROM).answer, "fake")
        self.assertEqual(check(real + copy + FROM).answer, "fake")

    def test_google_writes_one_line(self):
        real = f"Received: {STRANGER} by mx.google.com; x\nAuthentication-Results: mx.google.com; spf=fail smtp.mailfrom=northbank.example\n"
        copy = f"Authentication-Results: mx.google.com; {PASS}"
        self.assertEqual(check(real + copy + FROM).route.results[0].result, "fail")
        self.assertNotEqual(check(real + copy + FROM).answer, "clear")

    def test_the_senders_own_name_is_not_believed(self):
        """A server can call itself anything. Only the looked-up name and address count."""
        for stranger in ("from box.harbour.example (unknown [203.0.113.9])",
                         "from box.harbour.example (box.harbour.example [203.0.113.9] (may be forged))",
                         "from box.harbour.example ([203.0.113.9])",
                         "from box.harbour.example (x [10.0.0.1]) (unknown [203.0.113.9])"):
            with self.subTest(stranger):
                got = check(f"Received: {stranger} by mx.harbour.example; x\n"
                            f"Received: from [10.0.0.2] by box.harbour.example; x\nAuthentication-Results: box.harbour.example; {PASS}{FROM}")
                self.assertEqual(got.route.entry.ip, "203.0.113.9")
                self.assertEqual(got.route.results, [])

    def test_a_careless_service_is_never_very_sure(self):
        got = check(f"Received: {STRANGER} by mx.harbour.example; x\nAuthentication-Results: mx.harbour.example; {PASS}{FROM}")
        self.assertEqual((got.answer, got.sure), ("clear", "Fairly sure"))


    def test_results_at_the_end_are_not_believed(self):
        """Some services write them there, but a sender can too. Learned from real emails."""
        end = f"Received: {STRANGER} by mx.harbour.example; x\n{FROM}Authentication-Results: mx.harbour.example; {PASS}"
        self.assertEqual(check(end).answer, "unknown")
        known = check(end.replace("harbour.example", "b.hostedemail.com"))
        self.assertEqual((known.answer, known.sure), ("clear", "Fairly sure"))
        copy = f"Authentication-Results: mx.b.hostedemail.com; {FAIL}"
        self.assertEqual(check(end.replace("harbour.example", "b.hostedemail.com") + copy).answer, "fake")


class Names(unittest.TestCase):
    """What the tests with real emails taught."""

    def answer(self, name, address="a@fastdesk.example", extra=""):
        domain = address.rpartition("@")[2]
        return check(f"Delivered-To: jo@harbour.example\nReceived: {STRANGER} by mx.google.com; x\n"
                     f"Authentication-Results: mx.google.com; dkim=pass header.d={domain}; dmarc=pass header.from={domain}\n"
                     f"From: {name} <{address}>\n{extra}").answer

    def test_copied_names(self):
        for name in ("DHL Express", "D.H.L Express", "WellsFargo Bank", "Wells Fargo", "lCIoud", "Pay\u200bPal", "SamsCIub Access", "\u1d18\u1d00\u028f\u1d0d\u1d07\u0274\u1d1b", "lCIoud_Support_Team", "Bank of America", "L0U1S VU1TT0N", "Net\U000e0101flix"):
            with self.subTest(name):
                self.assertNotEqual(self.answer(name), "clear")
        self.assertEqual(self.answer("harbour.example support"), "fake")

    def test_honest_names(self):
        for name in ("R.Hughes", "Jo (via GitHub)", "Mr.George", "Jo Chase", "Front Office", "Jonathan S\u00e9lea", "Dr. dhl"):
            with self.subTest(name):
                self.assertEqual(self.answer(name, extra="Cc: x@selea.example\n"), "clear")

    def test_a_program_named_after_github(self):  # found in the second fair test
        for name in ("Northbank GitHub Bot (Jira)", "github-actions[bot] (via GitHub)"):
            found = judge.read(f"From: \"{name}\" <jira@northbank.example>\nSubject: x\n\nHi".encode()).findings
            self.assertFalse([f.title for f in found if f.strength == "weak"], name)

    def test_one_company_with_two_names(self):
        self.assertEqual(self.answer("iCloud", "noreply@email.apple.com"), "clear")
        self.assertEqual(self.answer("Facebook", "a@facebookmail.com"), "clear")
        self.assertEqual(self.answer("Microsoft", "a@apple.com"), "careful")

    def test_everyday_word_as_the_whole_name(self):
        self.assertEqual(self.answer("Booking"), "careful")
        self.assertEqual(self.answer("Booking", "booking@hotel.example"), "clear")
        self.assertEqual(self.answer("Office"), "clear")

    def test_invoice_service_that_shows_its_customer(self):
        name, answers = "jo@shop.example", "Reply-To: jo@shop.example\n"
        self.assertEqual(self.answer(name, extra=answers), "careful")
        self.assertEqual(self.answer(name), "fake")
        self.assertEqual(self.answer("service@paypal.com", extra="Reply-To: service@paypal.com\n"), "fake")

    def test_invisible_letters_in_the_subject(self):
        self.assertEqual(self.answer("", extra="Subject: Y\u034fo\u034fur account\n"), "careful")
        self.assertEqual(self.answer("", extra="Subject: \ufeffYour account\n"), "clear")

    def test_mixed_alphabets_in_a_name(self):
        self.assertEqual(self.answer("M\u043eon\u0440ay"), "fake")
        self.assertEqual(self.answer("Out\u1965ook"), "careful")
        for name in ("\u0418\u0432\u0430\u043d Petrov", "\u039d\u03af\u03ba\u03bf\u03c2", "IT-\u043e\u0442\u0434\u0435\u043b"):
            with self.subTest(name):
                self.assertNotEqual(self.answer(name), "fake")

    def test_own_company_without_results(self):
        mail = f"Delivered-To: jo@harbour.example\nReceived: {STRANGER} by mx.harbour.example; x\nFrom: IT <it@harbour.example>\n"
        note = "It claims to come from your own company, but came from outside"
        self.assertIn(note, [f.title for f in check(mail).of("note")])
        self.assertNotIn(note, [f.title for f in check(mail.replace("it@harbour", "it@northbank")).findings])
        bulk = f"Received: {STRANGER} by mx.harbour.example; x\nFrom: Shop <a@shop.example>\nTo: a@shop.example\n"
        self.assertNotIn(note, [f.title for f in check(bulk).findings])
        written = bulk.replace("; x", " for <jo@shop.example>; x")
        self.assertIn(note, [f.title for f in check(written).findings])

    def test_invalid_added_by_a_list(self):
        mail = f"Received: {STRANGER} by mx.harbour.example; x\nFrom: Kai <kai@paypal.com.INVALID>\n"
        self.assertEqual(check(mail).answer, "unknown")
        self.assertEqual(check(mail.replace("paypal", "paypa1")).answer, "fake")

    def test_spam_filters(self):
        for line in ("X-MS-Exchange-Organization-SCL: 6", "X-Spam-Status: Yes, score=9.1", "X-Spam-Flag: YES",
                     "X-Forefront-Antispam-Report: CIP:203.0.113.9;SCL:1;CAT:PHSH;"):
            with self.subTest(line):
                self.assertEqual(self.answer("Fast Desk", extra=line + "\n"), "careful")
        for line in ("X-MS-Exchange-Organization-SCL: 1", "X-Spam-Status: No, score=0.1",
                     "X-Forefront-Antispam-Report: CIP:203.0.113.9;SCL:1;CAT:NONE;"):
            with self.subTest(line):
                self.assertEqual(self.answer("Fast Desk", extra=line + "\n"), "clear")

    def test_stranger_on_shared_microsoft_servers(self):
        """All checks pass, but only because the company allows every Microsoft customer."""
        lines = (f"Received: {STRANGER} by mx.harbour.example; x\n"
                 "Authentication-Results: mx.harbour.example; spf=pass smtp.mailfrom=northbank.example; "
                 "dkim=pass header.d=%s; dmarc=pass header.from=northbank.example\nFrom: Offer <a@northbank.example>\n")
        self.assertEqual(check(lines % "stranger-example.onmicrosoft.com").answer, "careful")
        for honest in ("northbank.onmicrosoft.com", "northbankgmbh.onmicrosoft.com", "northbank.example", "fastdesk.example"):
            with self.subTest(honest):
                self.assertEqual(check(lines % honest).answer, "clear")

    def test_address_that_cannot_exist(self):
        for address in ("a@rttxorrxjgwfsh", "a@shop.client-8789"):
            with self.subTest(address):
                self.assertEqual(self.answer("Shop", address), "careful")

        for address in ("a@sarao.ac.za", "a@shop.com.bd", "a@shop.sg"):
            with self.subTest(address):
                self.assertEqual(self.answer("Shop", address), "clear")

    def test_subject_that_looks_like_a_sender(self):
        self.assertEqual(self.answer("", extra="Subject: Notify@northbank.example: Last reminder\n"), "careful")
        self.assertEqual(self.answer("", extra="Subject: Re: your question to a@northbank.example\n"), "clear")

    def test_free_address_for_testing(self):
        self.assertEqual(self.answer("Casino", "noreply@abc-1.firebaseapp.com"), "careful")

    def test_signed_by_google_for_a_customer(self):
        lines = (f"Received: {STRANGER} by mx.harbour.example; x\n"
                 "Authentication-Results: mx.harbour.example; dkim=pass header.d=%s.20260707.gappssmtp.com\n" + FROM)
        self.assertEqual(check(lines % "northbank-example").answer, "clear")
        self.assertEqual(check(lines % "fastdesk-example").answer, "careful")


class HonestLines(unittest.TestCase):
    def test_results_above_the_route(self):  # RFC 8601, example 4
        got = check(f"Authentication-Results: harbour.example; {PASS}Received: {STRANGER} by mx.harbour.example; x\n{FROM}")
        self.assertEqual((got.answer, got.sure), ("clear", "Very sure"))

    def test_an_inside_server_with_a_public_address(self):  # RFC 8601, example 5
        got = check("Received: from in.harbour.example (in.harbour.example [192.0.2.1]) by box.harbour.example; x\n"
                    f"Authentication-Results: harbour.example; {PASS}Received: {STRANGER} by in.harbour.example; x\n{FROM}")
        self.assertEqual((got.answer, got.route.entry.ip), ("clear", "203.0.113.9"))

    def test_a_filter_can_be_named(self):
        lines = ("Received: from gw.mailguard.example (gw.mailguard.example [198.51.100.9]) by mx.harbour.example; x\n"
                 f"Authentication-Results: gw.mailguard.example; {PASS}Received: {STRANGER} by gw.mailguard.example; x\n{FROM}")
        self.assertEqual(check(lines).answer, "unknown")
        self.assertEqual(check(lines, trusted=["mailguard.example"]).answer, "clear")

    def test_pasted_without_a_route(self):
        lines = f"Authentication-Results: mx.harbour.example; {PASS}{FROM}"
        self.assertEqual(check(lines).answer, "unknown")
        self.assertEqual(check(lines, trusted=["harbour.example"]).answer, "clear")


class ReadingLines(unittest.TestCase):
    def test_received_forms(self):
        for text, sender, checked, ip, by in (
                ("from a.test (b.test [203.0.113.1]) by c.test (Postfix) with ESMTP id 1; Mon, 21 Dec 2026 09:00:00 +0000", "a.test", "b.test", "203.0.113.1", "c.test"),
                ("from a.test (b.test. [203.0.113.1]) by c.test with ESMTPS id 1", "a.test", "b.test", "203.0.113.1", "c.test"),
                ("from A.test (2001:db8::1) by C.test (10.0.0.1) with Microsoft SMTP Server", "a.test", "", "2001:db8::1", "c.test"),
                ("from [203.0.113.1] (helo=a.test) by c.test with esmtp (Exim 4.98)", "203.0.113.1", "", "203.0.113.1", "c.test"),
                ("from unknown (HELO a.test) (203.0.113.1) by c.test with SMTP", "unknown", "", "203.0.113.1", "c.test"),
                ("from a.test ([IPv6:2001:db8::1]) by c.test", "a.test", "", "2001:db8::1", "c.test"),
                ("from a.test (HELO b.test) (203.0.113.1) by c.test (qpsmtpd/0.94) with ESMTP", "a.test", "a.test", "203.0.113.1", "c.test"),
                ("by 2002:a05:6a10:1::1 with SMTP id x", "", "", "", "2002:a05:6a10:1::1"),
                ("(qmail 12 invoked by uid 89); 21 Dec 2026 09:00:00 -0000", "", "", "", "")):
            with self.subTest(text):
                hop = parse_hop(text)
                self.assertEqual((hop.sender, hop.checked, hop.ip, hop.by), (sender, checked, ip, by))

    def test_result_forms(self):  # the long ones are from RFC 8601, appendix B
        for text, server, want in (
                ("example.org 1; none", "example.org", []),
                ("example.com; auth=pass (cram-md5) smtp.auth=sender@example.net; spf=pass smtp.mailfrom=example.net", "example.com", [("spf", "pass", "example.net")]),
                ('example.com; dkim=pass reason="good; signature" header.i=@mail-router.example.net; dkim=fail reason="bad signature" header.i=@newyork.example.com', "example.com",
                 [("dkim", "pass", "mail-router.example.net"), ("dkim", "fail", "newyork.example.com")]),
                ("foo.example.net (foobar) 1 (baz); dkim (Because I like it) / 1 (One yay) = (wait for it) fail policy (A dot can go here) . (like that) expired", "foo.example.net", [("dkim", "fail", "")]),
                ("spf=pass (sender IP is 192.0.2.1) smtp.mailfrom=a.test; dkim=none (message not signed) header.d=none;dmarc=bestguesspass action=none header.from=a.test", "",
                 [("spf", "pass", "a.test"), ("dkim", "none", ""), ("dmarc", "bestguesspass", "a.test")]),
                ("=?utf-8?q?spf=3Dnone_smtp=2Emailfrom=3Da=2Etest?=", "", [("spf", "none", "a.test")]),
                ("a.test; dkim=wonderful header.d=b.test; magic=pass", "a.test", [])):
            with self.subTest(text):
                got_server, results = parse_results(text)
                self.assertEqual((got_server, [(r.method, r.result, r.domain) for r in results]), (server, want))


if __name__ == "__main__":
    unittest.main()
