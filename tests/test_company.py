"""The check of your own company, and the script that updates the lists, with a made-up internet."""
import re
import unittest

import update_lists
from checker import company, domains
from checker.online import Online


def internet(**records):
    """records: name with _ for . and __ for a real _ , then a list of (number, text)."""
    known = {name.replace("__", "~").replace("_", ".").replace("~", "_"): data for name, data in records.items()}

    def get(url):
        hit = re.fullmatch(r"https://dns\.google/resolve\?name=([^&]+)&type=(\w+)", url)
        number = {"TXT": 16, "MX": 15, "NS": 2}[hit[2]]
        return 200, {"Status": 0, "Answer": [{"type": t, "data": d} for t, d in known.get(hit[1], []) if t == number]}
    return Online(get)


def check(name="northbank.example", **records):
    return [(kind, title) for kind, title, _ in company.check(name, internet(**records))]


class Company(unittest.TestCase):
    def test_nothing_is_set_up(self):
        self.assertEqual(check(), [("bad", "Anyone can write as northbank.example"), ("bad", "There is no list of allowed servers"),
                                   ("good", "The first look-alikes are free")])

    def test_well_done(self):
        points = check(__dmarc_northbank_example=[(16, '"v=DMARC1; p=reject; rua=mailto:a@northbank.example"')],
                       northbank_example=[(16, '"v=spf1 include:x.example -all"')], n0rthbank_example=[(2, "a."), (15, "0 b.")])
        self.assertEqual([kind for kind, _ in points], ["good", "good", "open"])

    def test_common_mistakes(self):
        for text, title in (("v=DMARC1; p=none", "Copies still arrive"), ("v=DMARC1; p=reject; t=y", "The DMARC rule is only a test"),
                            ("v=DMARC1; p=quarantine", "Copies go to the spam folder")):
            self.assertIn(title, [t for _, t in check(__dmarc_northbank_example=[(16, text)])], text)
        self.assertIn("There are two DMARC rules", [t for _, t in check(__dmarc_northbank_example=[(16, "v=DMARC1; p=none")] * 2)])
        for text, title in (("v=spf1 +all", "The list allows every server in the world"), ("v=spf1 a mx", "The list of allowed servers has no end"),
                            ("v=spf1 redirect=x.example", "There is a list of allowed servers")):
            self.assertIn(title, [t for _, t in check(northbank_example=[(16, text)])], text)

    def test_nobody_answers(self):
        points = company.check("northbank.example", Online(lambda url: (0, None)))
        self.assertEqual({kind for kind, _, _ in points}, {"open"})

    def test_strange_names(self):
        for name in ("", "com", "co.uk", "github.io", "a b", "../x", "1.2.3.4"):
            self.assertEqual(company.check(name, internet()), [], name)
        self.assertIn("northbank.example", company.as_text("northbank.example", []).lower())

    def test_copies(self):
        found = company.copies("maritime.example")
        self.assertIn("marltime.example", found)
        self.assertIn("rnaritime.example", found)
        self.assertLessEqual(len(found), company.MAX_COPIES)


class Lists(unittest.TestCase):
    def test_companies(self):
        rows = [("Harbour Lines Ltd", "https://www.harbourlines.example/en", 9), ("Harbour Lines", "https://other.example", 3),
                ("Page", "https://www.facebook.com/page", 90), ("City", "https://city.gov.sg", 50), ("Q12345", "https://q.example", 9),
                ("Broken", "https://[x", 9), ("Bad", "https://a b.example", 9)]
        self.assertEqual(update_lists.companies(rows), {"harbourlines": ["harbourlines.example"]})

    def test_a_changed_website_waits_for_you(self):
        old, new = {"a": "a.example", "gone": "g.example"}, {"a": ["evil.example"], "b": ["b.example", "c.example"]}
        self.assertEqual(update_lists.merge(old, new), ({"a": "a.example", "b": "b.example"}, {"a": ("a.example", "evil.example")}))
        self.assertEqual(update_lists.merge(old, new, ["a"])[0]["a"], "evil.example")

    def test_a_new_name_must_be_famous(self):
        rows = [(name, f"https://{name.lower()}.example", fame) for name, fame in (("Oldharbour", 7), ("Smallharbour", 7), ("Bigharbour", 30))]
        self.assertEqual(set(update_lists.choose({"oldharbour": "oldharbour.example"}, rows)), {"oldharbour", "bigharbour"})

    def test_the_lists_have_a_day(self):
        self.assertGreater(domains.lists_from().year, 2025)

    def test_a_wrong_suffix_list_is_refused(self):
        good = (domains.DATA / "public_suffix_list.dat").read_bytes()
        self.assertEqual(update_lists.check_suffixes(good), "")
        for bad in (b"", b"<html>", good[:len(good) // 2], good.replace(b"\ngithub.io\n", b"\n"), b"\xff\xfe"):
            self.assertTrue(update_lists.check_suffixes(bad))


if __name__ == "__main__":
    unittest.main()
