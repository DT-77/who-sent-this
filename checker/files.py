"""Finds links inside attached files: PDF, Word, Excel, PowerPoint, zip, invites and pictures.

Files are only searched as data in memory. Nothing is saved, started or shown, and there
are limits for the size, because a small file can unpack to a huge one.
"""

import io
import re
import time
import zipfile
import zlib
from html import unescape

from . import pictures, qr

MAX_UNPACKED = 8 * 1024 * 1024  # of one piece
MAX_PIECES = 400
MAX_PICTURES = 15

PICTURE = (b"\x89PNG", b"GIF8", b"\xff\xd8\xff")
URL = re.compile(r"https?://[^\s<>\"'\\\x00-\x1f]{1,2000}", re.I)


class Found:
    """What came out of the files of one email."""

    def __init__(self, seconds=4):
        self.end = time.monotonic() + seconds
        self.links = []     # (address, where it was)
        self.names = []     # files inside a zip
        self.outside = []   # documents that load something as soon as they are opened
        self.locked = []    # files that need a password
        self.payments = []  # who gets the money from a payment code
        self.pictures = MAX_PICTURES
        self.unread = 0     # pictures that were too many, too large or of another kind

    def late(self):
        return time.monotonic() > self.end

    def picture(self, data, where="in a picture"):
        if len(data) < 60:
            return
        if self.pictures <= 0 or self.late():
            self.unread += 1
            return
        self.pictures -= 1
        for text in qr.read(data, min(self.end, time.monotonic() + 2)):
            self._code(text, where)

    def drawn(self, text):
        for code in qr.drawn(text, min(self.end, time.monotonic() + 2)) if text.count("\u2588") > 60 else ():
            self._code(code, "made of letters")

    def _code(self, text, where):
        text = text.strip()
        payee = _payee(text)
        if payee:
            self.payments.append(payee)
            return
        if not re.match(r"https?:", text, re.I) and re.match(r"(?:www\.|[\w-]+(?:\.[\w-]+)+/)", text, re.I):
            text = "http://" + text  # phones open these too
        if re.match(r"https?:", text, re.I):
            self.links.append((text, f"in a QR code {where}"))


def _payee(text):
    """Payment codes hold a name. PayNow, PIX and many others share one form, European banks have another."""
    if text.startswith("BCD\n") or text.startswith("BCD\r\n"):
        lines = text.splitlines()
        return lines[5].strip()[:80] or "an unknown name" if len(lines) > 6 else ""
    if re.match(r"(?:bitcoin|ethereum|litecoin|monero):", text, re.I):
        return "a wallet with digital coins"
    if not text.startswith("000201"):
        return ""
    at, name = 0, "an unknown name"
    while at + 4 <= len(text) and text[at + 2:at + 4].isdecimal():
        size = int(text[at + 2:at + 4])
        if text[at:at + 2] == "59":
            name = text[at + 4:at + 4 + size].strip() or name
        at += 4 + size
    return name


def look(name, kind, data, found):
    """Looks at what a file is, and not only at its name."""
    start = data[:1024].lstrip()
    if data.startswith(PICTURE):
        found.picture(data)
    elif b"%PDF-" in start:
        _pdf(name, data, found)
    elif data.startswith(b"PK\x03\x04"):
        _zip(name, data, found)
    elif kind == "text/calendar" or start[:15].upper() == b"BEGIN:VCALENDAR":
        text = re.sub(r"\r?\n[ \t]", "", data[:MAX_UNPACKED].decode("utf-8", "replace"))  # long lines are folded
        _plain(re.sub(r"\\[nN]", " ", text), "in the invite", found)
    elif kind.startswith("image/") and b"<svg" not in start:
        found.unread += 1


def _plain(text, where, found):
    for hit in URL.finditer(text):
        if len(found.links) >= 300:
            break
        found.links.append((unescape(hit[0]).rstrip(".,;)"), where))


# --- Word, Excel, PowerPoint and zip ---------------------------------------------------

def _zip(name, data, found):
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as box:
            items = box.infolist()[:MAX_PIECES]
            office = any(item.filename == "[Content_Types].xml" for item in items)
            if any(item.flag_bits & 1 for item in items):
                found.locked.append(name)
            for item in items:
                if not office:
                    if not item.is_dir():
                        found.names.append(item.filename[:200])
                    continue
                if found.late():
                    break
                if item.filename.endswith("vbaProject.bin"):
                    found.names.append(name + " (with a small program inside)")
                if item.flag_bits & 1 or not re.search(r"\.rels$|/media/[^/]+$", item.filename):
                    continue
                with box.open(item) as file:
                    piece = file.read(MAX_UNPACKED)
                if item.filename.endswith(".rels"):
                    _relations(name, piece.decode("utf-8", "replace"), found)
                elif piece.startswith(PICTURE):
                    found.picture(piece, "in the document")
    except (zipfile.BadZipFile, zlib.error, NotImplementedError, RuntimeError, EOFError, OSError, ValueError):
        found.unread += 1


def _relations(name, text, found):
    """Word keeps each link in a small list beside the text."""
    for tag in re.findall(r"<Relationship\s[^<>]{1,6000}>", text)[:MAX_PIECES]:
        target = re.search(r"\bTarget\s*=\s*[\"']([^\"']*)", tag)
        if not target or not re.search(r"\bTargetMode\s*=\s*[\"']External", tag):
            continue
        address = unescape(target[1])
        if not re.match(r"https?:", address, re.I):
            continue
        found.links.append((address, "in the document"))
        if re.search(r"/(?:attachedTemplate|oleObject|frame|subDocument)[\"']", tag):
            found.outside.append((name, address))


# --- PDF -------------------------------------------------------------------------------

def _pdf(name, data, found):
    if re.search(rb"/Encrypt\s+\d", data):
        found.locked.append(name)
        return
    _uris(data, found)
    at = 0
    for _ in range(3000):
        at = data.find(b"stream", at)
        if at < 0 or found.late():
            break
        if data[at - 3:at] == b"end":
            at += 6
            continue
        begin = at + 6
        begin += 2 if data[begin:begin + 2] == b"\r\n" else 1
        end = data.find(b"endstream", begin)
        end = len(data) if end < 0 else end
        about = data[max(0, at - 1500):at]
        about = about[max(about.rfind(b" obj"), 0):]
        if b"/ObjStm" in about and b"/FlateDecode" in about:
            _uris(_unpack(data[begin:end]), found)
        elif re.search(rb"/Subtype\s*/Image\b", about):
            _picture(about, data[begin:end], found)
        at = end + 9


def _unpack(data, most=MAX_UNPACKED):
    try:
        return zlib.decompressobj().decompress(data, most)
    except zlib.error:
        return b""


def _uris(data, found):
    for hit in re.finditer(rb"/URI\s*(?:\(((?:[^()\\]|\\[\s\S]|\([^()\\]{0,200}\)){1,4000})\)|<([0-9A-Fa-f\s]{2,8000})>)", data):
        if len(found.links) >= 300:
            break
        if hit[2]:
            text = re.sub(rb"\s", b"", hit[2])
            text = bytes.fromhex(text[:len(text) // 2 * 2].decode())
        else:
            text = re.sub(rb"\\(?:([0-7]{1,3})|\r?\n|([\s\S]))",
                          lambda m: bytes([int(m[1], 8) & 255]) if m[1] else m[2] or b"", hit[1])
        text = text.decode("utf-16", "replace") if text[:2] in (b"\xfe\xff", b"\xff\xfe") else text.decode("utf-8", "replace")
        if re.match(r"\s*https?:", text, re.I):
            found.links.append((text.strip(), "in the PDF"))


def _picture(about, data, found):
    """A picture in a PDF can be a whole JPEG, or only its dots."""
    if b"/DCTDecode" in about and data[:3] == b"\xff\xd8\xff":
        found.picture(data, "in the PDF")
        return

    def number(word, other=0):
        hit = re.search(rb"/" + word + rb"\s+(\d{1,6})\b(?!\s+\d+\s+R)", about)
        return int(hit[1]) if hit else other

    width, height, bits = number(b"Width"), number(b"Height"), number(b"BitsPerComponent", 1)
    if b"/FlateDecode" not in about or bits not in (1, 8) or not 21 <= width <= 5000 or not 21 <= height <= 5000 \
            or width * height > pictures.MAX_DOTS or found.pictures <= 0 or found.late():
        return
    guess = number(b"Predictor", 1)
    raw = _unpack(data, (width * 4 + 1) * height)
    for colours in (1, 3, 4):
        line = (width * colours * bits + 7) // 8
        if len(raw) in range((line + (guess > 9)) * height, (line + (guess > 9)) * height + 3):
            break
    else:
        return
    if guess > 9:
        rows, last = [], bytearray(line)
        for y in range(height):
            if found.late():
                return
            begin = y * (line + 1)
            try:
                last = pictures.unfilter(raw[begin], bytearray(raw[begin + 1:begin + 1 + line]), last, max(1, colours * bits // 8))
            except pictures.Unreadable:
                return
            rows.append(last)
        raw = b"".join(rows)
    raw = raw[:line * height]
    if bits == 1:
        if colours > 1:
            return
        table = [bytes(255 if byte >> i & 1 else 0 for i in range(7, -1, -1)) for byte in range(256)]
        shades = b"".join(b"".join([table[b] for b in raw[y * line:(y + 1) * line]])[:width] for y in range(height))
    elif colours == 4:  # printing colours: the more ink, the darker
        shades = bytes([max(0, 255 - (c + m + m + y) // 4 - k)
                        for c, m, y, k in zip(raw[0::4], raw[1::4], raw[2::4], raw[3::4])])
    else:
        shades = pictures.grey(width, height, raw, colours)
    found.pictures -= 1
    for text in qr.search(width, height, shades, min(found.end, time.monotonic() + 2)):
        found._code(text, "in the PDF")
