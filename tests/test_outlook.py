"""Outlook files. The test builds a small one itself, so that no real email is in here."""
import io
import random
import struct
import unittest

from checker import headers, judge, outlook, text

TOP = ("Received: from mail.harbour.example (mail.harbour.example. [192.0.2.7]) by mx.google.com with ESMTPS id a1; "
       "Mon, 21 Dec 2026 01:00:04 -0800\r\nAuthentication-Results: mx.google.com; dkim=pass header.i=@harbour.example; "
       "spf=pass smtp.mailfrom=x@harbour.example; dmarc=pass header.from=harbour.example\r\n"
       'From: Kim <kim@harbour.example>\r\nContent-Type: multipart/mixed;\r\n\tboundary="gone"\r\nSubject: Hi\r\n\r\n')
END, FREE = 0xFFFFFFFE, 0xFFFFFFFF


def disk(tree):
    """Writes a small disk: names -> bytes, or another dict for a folder."""
    entries, big, small, small_next = [], [], b"", []

    def add(name, kind, content):
        number = len(entries)
        entries.append([name, kind, FREE, FREE, 0, 0])
        if kind == 2:
            nonlocal small
            entries[number][5] = len(content)
            if len(content) >= 4096:
                entries[number][4] = ("big", len(big))
                big.append(content)
            else:
                first = len(small_next)
                count = -(-len(content) // 64)
                entries[number][4] = first if count else END
                small_next.extend(list(range(first + 1, first + count)) + [END] if count else [])
                small += content.ljust(count * 64, b"\0")
        else:
            children = [add(n, 1 if isinstance(c, dict) else 2, c) for n, c in content.items()]
            for one, two in zip(children, children[1:]):  # a tree with only right branches
                entries[one][2] = two
            entries[number][3] = children[0] if children else FREE
        return number

    add("Root Entry", 5, tree)
    chains, sectors = [], []

    def store(content):
        first = len(sectors)
        count = max(1, -(-len(content) // 512))
        sectors.extend(content[i * 512:i * 512 + 512].ljust(512, b"\0") for i in range(count))
        chains.extend(list(range(first + 1, first + count)) + [END])
        return first

    places = [store(content) for content in big]
    entries[0][4], entries[0][5] = store(small), len(small)
    small_first = store(struct.pack(f"<{len(small_next)}I", *small_next).ljust(512, b"\xff"))
    raw = b""
    for name, kind, right, child, start, size in entries:
        start = places[start[1]] if isinstance(start, tuple) else start
        word = name.encode("utf-16-le") + b"\0\0"
        raw += (word.ljust(64, b"\0") + struct.pack("<HBBIII", len(word), kind, 1, FREE, right, child)).ljust(116, b"\0")
        raw += struct.pack("<IQ", start, size)
    listing = store(raw)
    count = 1
    while count * 128 < len(chains) + count:
        count += 1
    table = chains + [0xFFFFFFFD] * count
    fat = list(range(len(sectors), len(sectors) + count))
    top = outlook.MAGIC + bytes(16) + struct.pack("<HHHHH6x", 62, 3, 0xFFFE, 9, 6)
    top += struct.pack("<9I", 0, count, listing, 0, 4096, small_first, 1, END, 0)
    top += struct.pack("<109I", *(fat + [FREE] * (109 - count)))
    return top + b"".join(sectors) + struct.pack(f"<{count * 128}I", *(table + [FREE] * (count * 128 - len(table))))


def words(number, value):
    return {f"__substg1.0_{number}001F": value.encode("utf-16-le")}


def msg(top=TOP, **more):
    tree = {**words("007D", top), **words("1000", "Hello, this is long enough. " * 200)}
    tree.update(more)
    return disk({name: content for name, content in tree.items() if content is not None})


def answer(data):
    return judge.read(headers.load(io.BytesIO(data)))


class Outlook(unittest.TestCase):
    def test_a_normal_one(self):
        page = {"__substg1.0_10130102": b'<a href="https://evil.example/x">northbank.example</a>'}
        data = headers.load(io.BytesIO(msg(**page)))
        self.assertEqual([link.host for link in text.read(data).links], ["evil.example"])
        report = answer(msg())
        self.assertEqual((report.answer, report.sender), ("clear", "kim@harbour.example"))

    def test_without_the_hidden_lines(self):
        tree = {**words("0C1A", "Kim"), **words("5D01", "kim@harbour.example"), **words("0037", "Hi\r\nX-Bad: 1")}
        data = headers.load(io.BytesIO(disk(tree)))
        report = judge.read(data)
        self.assertEqual((report.answer, report.sender, report.subject), ("unknown", "kim@harbour.example", "Hi X-Bad: 1"))
        self.assertIn("Outlook didn't keep the hidden lines", [f.title for f in report.findings])

    def test_attached_files(self):
        file = {**words("3707", "invoice.exe"), "__substg1.0_37010102": b"MZ"}
        inner = {**words("3001", "old"), "__substg1.0_3701000D": {**words("0C1A", "Jo"), **words("1000", "Inside")}}
        data = headers.load(io.BytesIO(msg(**{"__attach_version1.0_#00000000": file, "__attach_version1.0_#00000001": inner})))
        body = text.read(data)
        self.assertEqual(body.files, ["invoice.exe", "old"])
        self.assertIn('From: "Jo"', body.inside[0].decode())
        self.assertEqual(judge.read(data).answer, "fake")

    def test_a_msg_inside_an_email(self):
        import base64
        email = (TOP.replace("\r\n\r\n", '\r\n').replace('"gone"', '"x"') + "\r\n--x\r\nContent-Type: application/vnd.ms-outlook; "
                 'name="a.msg"\r\nContent-Disposition: attachment\r\nContent-Transfer-Encoding: base64\r\n\r\n'
                 + base64.b64encode(msg()).decode() + "\r\n--x--\r\n").encode()
        inside = text.read(email).inside
        self.assertEqual(judge.read(inside[0]).sender, "kim@harbour.example")

    def test_packed_text(self):
        # the example that Microsoft gives in MS-OXRTFCP
        packed = bytes.fromhex("2d0000002b0000004c5a4675f1c5c7a703000a007263706731323542320af32068656c090020627705b06c647d0a800fa0")
        self.assertEqual(outlook._unpack(packed), b"{\\rtf1\\ansi\\ansicpg1252\\pard hello world}\r\n")
        rich = (rb'{\rtf1\ansi\fromhtml1 {\*\htmltag64 <p>}\htmlrtf {\htmlrtf0 {\*\htmltag84 <a href="https://a.example/?b=\'41">}'
                rb"Pay{\*\htmltag92 </a>}\htmlrtf }\htmlrtf0 }")
        self.assertEqual(outlook._page(rich).strip(), b'<p><a href="https://a.example/?b=A">Pay</a>')
        self.assertIn(b"https://b.example", outlook._page(rb'{\rtf1{\field{\*\fldinst HYPERLINK "https://b.example"}}}'))

    def test_damaged_files(self):
        rng = random.Random(2)
        for bad in (outlook.MAGIC, outlook.MAGIC + bytes(600), msg()[:700]):
            with self.assertRaises(headers.NotAnEmail):
                headers.load(io.BytesIO(bad))
        good = msg(**{"__attach_version1.0_#00000000": {**words("3707", "a.pdf"), "__substg1.0_37010102": b"%PDF-1.7" * 700}})
        for _ in range(300):
            bad = bytearray(good)
            for _ in range(rng.randrange(1, 20)):
                bad[rng.randrange(len(bad))] = rng.randrange(256)
            try:
                judge.read(headers.load(io.BytesIO(bytes(bad))))
            except headers.NotAnEmail:
                pass


if __name__ == "__main__":
    unittest.main()
