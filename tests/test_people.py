"""Suppliers, bosses and requests for money, built after real cases. All names are made up."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from checker import asks, judge, people

TOP = ("Received: from mail.{d} (mail.{d}. [192.0.2.7]) by mx.google.com with ESMTPS id a1; Mon, 21 Dec 2026 01:00:04 -0800\n"
       "Authentication-Results: mx.google.com; dkim=pass header.i=@{d}; spf=pass smtp.mailfrom=x@{d}; dmarc=pass header.from={d}\n"
       "From: {f}\nTo: sam@northbank.example\n{more}Subject: Invoice\nContent-Type: text/plain\n\n{text}\n")


def email(sender, text="See you on Monday.", more=""):
    domain = sender.rpartition("@")[2].strip(" >")
    return TOP.format(d=domain, f=sender, more=more, text=text).encode()


def contacts(*lines):
    with tempfile.TemporaryDirectory() as place:
        path = Path(place) / "people.txt"
        path.write_text("\n".join(lines), encoding="utf-8")
        return people.read(path)


def answer(data, *lines):
    report = judge.read(data, people=contacts(*lines) if lines else None)
    return report.answer, [f.title for f in report.findings if f.strength in ("strong", "weak")], report


def setUpModule():
    """freemail.example plays a service where anyone can get a mailbox, so no real person's address is needed."""
    free = mock.patch("checker.domains.free_mail", return_value=frozenset(["freemail.example"]))
    free.start()
    unittest.addModuleCleanup(free.stop)


class Suppliers(unittest.TestCase):
    PAY = "Please note that our bank details have changed. Kindly pay invoice 4471 to the new account."

    def test_one_letter_swapped(self):
        """July 2024: an l instead of an i, and 42 million US dollars were sent."""
        fake = email("Orders <orders@maritlme-fuels.example>", self.PAY)
        self.assertEqual(answer(fake)[0], "careful")  # without contacts, only the request stands out
        result, titles, _ = answer(fake, "Orders, orders@maritime-fuels.example")
        self.assertEqual(result, "fake")
        self.assertIn("maritlme-fuels.example looks like maritime-fuels.example", titles)

    def test_the_real_name_stands_below(self):
        """A copied conversation gives the scammer away, without any list."""
        old = "\n\nOn Monday, Kim <kim@maritime-fuels.example> wrote:\n> Here is the invoice."
        self.assertEqual(answer(email("Kim <kim@maritlme-fuels.example>", self.PAY + old))[0], "fake")
        self.assertEqual(answer(email("Kim <kim@maritime-fuels.example>", "Thank you." + old))[0], "clear")

    def test_invented_people_in_copy(self):
        more = "Cc: Boss <lee@maritime-fuels.example>, Bank <lee@maritlme-fuels.example>\n"
        self.assertEqual(answer(email("Kim <kim@harbour.example>", more=more))[0], "fake")

    def test_the_real_mailbox_of_a_supplier(self):
        """2024: the emails came from a client's own mailbox, so every check passed."""
        result, titles, report = answer(email("Kim <kim@maritime-fuels.example>", self.PAY), "kim@maritime-fuels.example")
        self.assertEqual((result, titles), ("careful", ["It says that a bank account has changed"]))
        self.assertIn("don't ask by answering", report.todo[0])

    def test_same_mail_service(self):
        fake = email("Kim <kim.suppl1er@freemail.example>")
        self.assertEqual(answer(fake, "kim.supplier@freemail.example")[0], "fake")
        self.assertEqual(answer(email("Kim <kim.tan@freemail.example>"), "kim.supplier@freemail.example")[0], "clear")


class Boss(unittest.TestCase):
    CARDS = "I'm in a meeting. Can you buy ten gift cards for our clients? Scratch the back and send me the codes."

    def test_gift_cards(self):
        """2026: the boss's name, a free mailbox, and gift cards."""
        fake = email("Lee Harbour <office.desk77@freemail.example>", self.CARDS)
        self.assertEqual(answer(fake)[0], "careful")
        self.assertEqual(answer(fake, "Lee Harbour <lee@northbank.example>")[0], "fake")

    def test_the_boss_writes_from_home(self):
        home = email("\"Harbour, Lee\" <lee.harbour@freemail.example>")
        self.assertEqual(answer(home, "Lee Harbour <lee@northbank.example>")[0], "careful")
        self.assertEqual(answer(home, "Lee Harbour <lee@northbank.example>", "lee.harbour@freemail.example")[0], "clear")
        self.assertEqual(answer(home, "Lee <lee@northbank.example>")[0], "clear")  # one word is not enough

    def test_the_first_small_question(self):
        notes = judge.read(email("Lee <desk77@freemail.example>", "Are you available? I need a quick favour.")).findings
        self.assertIn("It only asks if you have time", [f.title for f in notes])


class Requests(unittest.TestCase):
    def test_bank(self):
        for text in ("We have recently changed our bank account, please update your records.",
                     "I need to change my direct deposit details before the next payroll.",
                     "Kindly transfer the balance to our new account in Timor-Leste.",
                     "Our usual account is under audit, so we can't receive payments there."):
            self.assertEqual((asks.asked(text) or "-")[0], "bank", text)

    def test_normal_business(self):
        for text in ("Your monthly bank account statement is ready.", "You have changed your password.",
                     "Please update your payment method in the settings of your new account.",
                     "There is a chunk of change in my bank account.", "Buy gift cards for your family this Christmas.", "The bank said that the wire arrived on Monday.",
                     "Are you free on Saturday?", "We updated our privacy policy and account settings."):
            self.assertIsNone(asks.asked(text), text)


    def test_gift_cards(self):
        for text in ("I need your assistance with purchasing (Google Play gift cards) for my friend.",
                     "Could you please send me the photo attachment of the gift cards?",
                     "Can you get five Apple gift cards from any store nearby?"):
            self.assertEqual((asks.asked(text) or "-")[0], "gift", text)


class Contacts(unittest.TestCase):
    def test_a_folder_with_old_emails(self):
        with tempfile.TemporaryDirectory() as place:
            (Path(place) / "in").mkdir()
            (Path(place) / "in" / "a.eml").write_bytes(email("Kim Tan <kim@maritime-fuels.example>"))
            (Path(place) / "b.eml").write_bytes(b"\xd0\xcf\x11\xe0 not an email")
            known = people.read(place)
        self.assertEqual(known.names, {"kim@maritime-fuels.example": "Kim Tan"})
        self.assertEqual(known.called("TAN, Kim"), ["kim@maritime-fuels.example"])

    def test_all_kinds_of_lines(self):
        known = contacts("# my people", "Kim Tan;kim@harbour.example", '"Lee, Jo" <jo@harbour.example>', "northbank.example", "nothing")
        self.assertEqual(sorted(known.names), ["jo@harbour.example", "kim@harbour.example"])
        self.assertEqual(known.domains, {"harbour.example", "northbank.example"})
        self.assertEqual(known.called("Jo Lee"), ["jo@harbour.example"])


class LongList(unittest.TestCase):
    def test_every_large_company(self):
        from checker import domains
        find = domains.company_index().find
        for fake in ("lidI.com", "carref0ur.com", "lidl-support.shop", "lidl.com.account.shop"):
            self.assertTrue(find(fake), fake)
        self.assertIsNone(find("mail-archive.com", words=False))  # found in the fair test
        for real in ("lidl.com", "shop.lidl.de", "northbank.example", "perl.org", "github.io"):
            self.assertIsNone(find(real), real)


if __name__ == "__main__":
    unittest.main()
