"""Turns an Outlook .msg file into a normal email, so that the rest of the tool can read it.

A .msg file is a small disk in a file (Microsoft describes it in MS-CFB and MS-OXMSG).
Only the parts that matter here are taken out. Nothing is saved or started.
"""

import base64
import re
import struct

MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
MAX_ENTRIES = 20000
MAX_ATTACHED = 60
MAX_DEPTH = 4
START_WORDS = (b"{\\rtf1\\ansi\\mac\\deff0\\deftab720{\\fonttbl;}{\\f0\\fnil \\froman \\fswiss \\fmodern \\fscript "
               b"\\fdecor MS Sans SerifSymbolArialTimes New RomanCourier{\\colortbl\\red0\\green0\\blue0\r\n\\par "
               b"\\pard\\plain\\f0\\fs20\\b\\i\\u\\tab\\tx")


class FromOutlook(bytes):
    """A normal email that was made from a .msg file, so its signature can't be checked again."""
    complete = True  # it still has the hidden lines


class Damaged(Exception):
    pass


class _Disk:
    def __init__(self, data):
        self.data = data
        big, small = struct.unpack("<HH", data[30:34])
        if big not in (9, 12) or small != 6:
            raise Damaged
        self.size = 1 << big
        first, _, self.limit, small_start, _, more, _ = struct.unpack("<7I", data[48:76])
        places = list(struct.unpack("<109I", data[76:512]))
        seen = set()
        while more < 0xFFFFFFFA and more not in seen and len(seen) < 1000:
            seen.add(more)
            part = self._numbers(more)
            places += part[:-1]
            more = part[-1]
        self.next = [n for place in places if place < 0xFFFFFFFA for n in self._numbers(place)]
        entries = self._chain(first, self.next, self._sector, len(data))
        self.entries = [entries[i:i + 128] for i in range(0, min(len(entries), MAX_ENTRIES * 128), 128)]
        self.next_small = [n[0] for n in struct.iter_unpack("<I", self._chain(small_start, self.next, self._sector, len(data)))]
        self.small = self._chain(struct.unpack("<I", self.entries[0][116:120])[0], self.next, self._sector, len(data))

    def _sector(self, number):
        return self.data[(number + 1) * self.size:(number + 2) * self.size]

    def _numbers(self, number):
        part = self._sector(number)
        if len(part) != self.size:
            raise Damaged
        return list(struct.unpack(f"<{self.size // 4}I", part))

    def _chain(self, number, table, read, size):
        out, have, left = [], 0, len(table)
        while number < len(table) and have < size and left:
            out.append(read(number))
            have += len(out[-1])
            number = table[number]
            left -= 1  # a circle would never end
        return b"".join(out)[:size]

    def content(self, entry):
        start, size = struct.unpack("<II", entry[116:124])
        size = min(size, len(self.data))
        if size < self.limit:
            return self._chain(start, self.next_small, lambda n: self.small[n * 64:n * 64 + 64], size)
        return self._chain(start, self.next, self._sector, size)

    def folder(self, entry):
        """Name -> entry, for everything in one folder."""
        found, todo, seen = {}, [struct.unpack("<I", entry[76:80])[0]], set()
        while todo:
            number = todo.pop()
            if number >= len(self.entries) or number in seen:
                continue
            seen.add(number)
            item = self.entries[number]
            length = min(struct.unpack("<H", item[64:66])[0], 64)
            found[item[:max(0, length - 2)].decode("utf-16-le", "replace").lower()] = item
            todo += struct.unpack("<II", item[68:76])
        return found


def convert(data):
    """Returns a FromOutlook, or raises Damaged."""
    try:
        disk = _Disk(data)
        return _message(disk, disk.entries[0], 0)
    except (struct.error, IndexError, ValueError, RecursionError):
        raise Damaged from None


def _get(disk, folder, number):
    """One value: as text if it's a text, and else as bytes."""
    item = folder.get(f"__substg1.0_{number}001f")
    if item:
        return disk.content(item).decode("utf-16-le", "replace").rstrip("\0")
    item = folder.get(f"__substg1.0_{number}001e")
    if item:
        raw = disk.content(item).rstrip(b"\0")
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError:
            return raw.decode("cp1252", "replace")
    item = folder.get(f"__substg1.0_{number}0102")
    return disk.content(item) if item else ""


def _message(disk, entry, depth):
    folder = disk.folder(entry)

    def text(number):
        value = _get(disk, folder, number)
        return value if isinstance(value, str) else value.decode("latin-1")

    top = re.split(r"\r?\n\r?\n", text("007d").strip("\r\n\0 "), maxsplit=1)[0]
    lines = re.sub(r"\r\n?", "\n", top).split("\n")
    keep, skip = [], False
    for line in lines:
        if line[:1] not in (" ", "\t"):  # the parts are put together again below
            skip = bool(re.match(r"(?:content-[\w-]+|mime-version)\s*:|microsoft mail internet headers", line, re.I))
        if not skip:
            keep.append(line)
    top = "\n".join(keep).strip("\n")
    complete = bool(re.search(r"^received\s*:", top, re.I | re.M))
    if not re.search(r"^from\s*:", top, re.I | re.M):
        name, address = (re.sub(r"[\"<>\r\n\0]", " ", text(n)).strip() for n in ("0c1a", "5d01"))
        address = address or (text("0c1f") if "@" in text("0c1f") else "")
        line = f'From: "{name}" <{address}>' if address else f'From: "{name}"'
        top = "\n".join(filter(None, [top, line]))
    for name, number in (("Subject", "0037"), ("To", "0e04")):
        if not re.search(rf"^{name}\s*:", top, re.I | re.M):
            top += f"\n{name}: " + " ".join(text(number).replace("\0", "").split())

    parts = []
    page, plain = _get(disk, folder, "1013"), text("1000")
    if isinstance(page, str):
        page = page.encode("utf-8", "replace")
    if not page:
        packed = _get(disk, folder, "1009")
        page = _page(_unpack(packed)) if isinstance(packed, bytes) else b""
    if plain or not page:
        parts.append(("text/plain; charset=utf-8", "", plain.encode("utf-8", "replace")))
    if page:
        kind = re.search(rb"charset=[\"']?([\w-]+)", page[:3000])
        parts.append((f"text/html; charset={kind[1].decode() if kind else 'utf-8'}", "", page))
    count = 0
    for name, item in sorted(folder.items()):
        if name.startswith("__attach") and count < MAX_ATTACHED:
            count += 1
            parts += _attachment(disk, item, depth)
    mark = "=_from_outlook"
    out = [top.encode("utf-8", "replace"), b"MIME-Version: 1.0", f'Content-Type: multipart/mixed; boundary="{mark}"'.encode(), b""]
    for kind, name, content in parts:
        out.append(f"--{mark}\nContent-Type: {kind}".encode("utf-8", "replace"))
        if name:
            name = re.sub(r"[\"\r\n\0]", "_", name)
            out.append(f'Content-Disposition: attachment; filename="{name}"'.encode("utf-8", "replace"))
        out += [b"Content-Transfer-Encoding: base64", b"", base64.encodebytes(content)]
    out.append(f"--{mark}--\n".encode())
    made = FromOutlook(b"\n".join(out))
    made.complete = complete
    return made


def _attachment(disk, entry, depth):
    folder = disk.folder(entry)

    def text(number):
        value = _get(disk, folder, number)
        return value if isinstance(value, str) else ""

    name = text("3707") or text("3704") or text("3001") or "file"
    inner = folder.get("__substg1.0_3701000d")
    if inner:  # another email
        return [("message/rfc822", name, bytes(_message(disk, inner, depth + 1)))] if depth < MAX_DEPTH else []
    content = _get(disk, folder, "3701")
    kind = re.sub(r"[^\w/.+-]", "", text("370e")) or "application/octet-stream"
    if kind.startswith(("multipart/", "message/")):
        kind = "application/octet-stream"
    return [(kind, name, content)] if isinstance(content, bytes) else []


def _unpack(data):
    """Outlook packs formatted text in its own way (MS-OXRTFCP)."""
    if len(data) < 16:
        return b""
    size, kind = struct.unpack("<I4s", data[4:12])
    if kind != b"LZFu":
        return data[16:]
    size = min(size, 16 * 1024 * 1024)
    out, at = bytearray(START_WORDS), 16
    want = size + len(START_WORDS)
    while at < len(data) and len(out) < want:
        flags = data[at]
        at += 1
        for bit in range(8):
            if at >= len(data):
                break
            if not flags >> bit & 1:
                out.append(data[at])
                at += 1
                continue
            if at + 1 >= len(data):
                break
            place, length = data[at] << 4 | data[at + 1] >> 4, (data[at + 1] & 15) + 2
            at += 2
            here = len(out) & 4095  # it points into the last 4,096 letters
            if place == here:
                at = len(data)
                break
            back = (here - place) & 4095
            if back > len(out):
                return bytes(out[len(START_WORDS):])
            for _ in range(length):
                out.append(out[-back])
    return bytes(out[len(START_WORDS):want])


def _page(rich):
    """The web page that Outlook hid in the formatted text, or its links."""
    if b"\\fromhtml" in rich[:3000]:
        text = re.sub(rb"\\htmlrtf\b ?[\s\S]{0,5000}?\\htmlrtf0 ?", b"", rich[rich.find(b"\\*\\htmltag") - 1:])
        text = re.sub(rb"\{\\\*\\mhtmltag\d* ?[^{}]{0,20000}\}", b"", text)
        page = re.sub(rb"\\'([0-9a-fA-F]{2})", lambda m: bytes([int(m[1], 16)]), text)
        page = re.sub(rb"\\\*?\\?htmltag\d* ?", b"", page)
        page = re.sub(rb"\\u(\d{1,5}) ?\??", lambda m: b"&#" + m[1] + b";", page)
        page = re.sub(rb"\\(?:par|line)\b ?", b"\n", page).replace(b"\\tab ", b"\t")
        return re.sub(rb"\\[a-z]{1,30}-?\d{0,10} ?|(?<!\\)[{}\r\n]", b"", page).replace(b"\\{", b"{").replace(b"\\}", b"}").replace(b"\\\\", b"\\")
    links = re.findall(rb"HYPERLINK\s+\"([^\"\r\n]{4,2000})\"", rich)[:300]
    return b"".join(b'<a href="' + link.replace(b"<", b"%3C").replace(b">", b"%3E") + b'"></a>' for link in links)
