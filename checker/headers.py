"""Reads the top part of an email, and treats every byte of it as hostile.

Reading stops at the first empty line. The text below it is the job of text.py.
"""

import re
import unicodedata
from dataclasses import dataclass, field
from email.header import decode_header

from . import outlook

MAX_FILE = 25 * 1024 * 1024
MAX_BYTES = 256 * 1024   # of the headers
MAX_HEADERS = 500
MAX_VALUE = 16 * 1024    # letters in one header
MAX_ADDRESSES = 50

NAME = re.compile(r"([!-9;-~]{1,100})[ \t]*:(.*)", re.S)
ADDRESS = re.compile(r"[^\s<>\"(),:;\\\[\]@]+@[^\s<>\"(),:;\\\[\]@]+")


class NotAnEmail(Exception):
    """The input can't be read as email headers. The text says why."""


@dataclass
class Header:
    name: str      # in small letters
    value: str     # on one line


@dataclass
class Email:
    headers: list
    broken_lines: int = 0
    cut: bool = False

    def all(self, name):
        return [h.value for h in self.headers if h.name == name]

    def first(self, name):
        return next(iter(self.all(name)), "")


@dataclass
class Address:
    name: str      # the name that a mail program shows
    address: str
    extra: list = field(default_factory=list)  # more <addresses> in the same entry

    @property
    def local(self):
        return self.address.rpartition("@")[0]

    @property
    def domain(self):
        return self.address.rpartition("@")[2].lower().rstrip(".")


def load(stream):
    """Reads a whole email from an open binary file."""
    data = stream.read(MAX_FILE)
    if data.startswith(outlook.MAGIC):
        try:
            return outlook.convert(data)
        except outlook.Damaged:
            raise NotAnEmail("This looks like an Outlook .msg file, but it's damaged or isn't an email.") from None
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):  # what Windows PowerShell writes
        data = data.decode("utf-16", "replace").encode("utf-8")
    return data.removeprefix(b"\xef\xbb\xbf")


def read(stream):
    """Reads headers from an open binary file."""
    data = stream.read(MAX_BYTES + 1)
    return parse(data[:MAX_BYTES], cut=len(data) > MAX_BYTES)


def parse(data, cut=False):
    text = _decode(data)
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    while lines and not lines[0].strip():
        lines.pop(0)

    mail = Email([], cut=cut)
    parts = None  # the pieces of the header that is being read
    for number, line in enumerate(lines):
        if not line.strip():
            mail.cut = False  # all headers were read, only the text was cut off
            break
        if line[0] in " \t":
            if parts is not None:
                parts[1].append(line.strip())
            continue
        match = NAME.fullmatch(line)
        if not match:
            if not (number == 0 and line.startswith("From ")):  # first line of an mbox file
                mail.broken_lines += 1
            parts = None
            continue
        if len(mail.headers) >= MAX_HEADERS:
            mail.cut = True
            break
        parts = (match[1].lower(), [match[2].strip()])
        mail.headers.append(parts)
    mail.headers = [Header(name, " ".join(p for p in pieces if p)[:MAX_VALUE])
                    for name, pieces in mail.headers]
    if not mail.headers:
        raise NotAnEmail("There are no email headers in this. It needs the full headers, "
                         "with lines such as \"Received:\" and \"From:\".")
    return mail


def _decode(data):
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):  # what Windows PowerShell writes
        return data.decode("utf-16", "replace")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        if error.start >= len(data) - 3:  # only the last letter was cut in half
            return data.decode("utf-8-sig", "replace")
        return data.decode("latin-1")


def decode_words(text):
    """Turns =?utf-8?B?...?= into normal text."""
    text = text[:2000]
    if "=?" not in text:
        return text
    try:
        parts = decode_header(text)
    except Exception:  # broken on purpose, so show it as it is
        return text
    out = ""
    for part, charset in parts:
        if isinstance(part, bytes):
            try:
                part = part.decode(charset or "latin-1", "replace")
            except (LookupError, ValueError):
                part = part.decode("latin-1")
        out += part
    return out


def show(text, limit=300):
    """Makes text from an email safe to print: no control codes, no invisible letters."""
    out = []
    for letter in text[:limit]:
        if letter in "\t\n\r":
            out.append(" ")
        elif unicodedata.category(letter) in ("Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp") \
                or "\U000e0100" <= letter <= "\U000e01ef":
            out.append(f"<U+{ord(letter):04X}>")
        else:
            out.append(letter)
    return "".join(out) + ("..." if len(text) > limit else "")


def addresses(value):
    """Splits a From, To or Reply-To header into its addresses."""
    found = []
    name, comment, angles, angle = [], [], [], None
    quoted, depth, i = False, 0, 0

    def finish():
        words = "".join(name).strip()
        inside = [a for a in ("".join(a.split()) for a in angles) if "@" in a]
        inside = [a.rpartition(":")[2] if a.startswith("@") else a for a in inside]
        if inside:
            found.append(Address(decode_words(words or "".join(comment).strip()),
                                 inside[0], inside[1:]))
        elif ADDRESS.fullmatch(words):
            found.append(Address(decode_words("".join(comment).strip()), words))
        elif "@" in words:  # an address in a form that can't be read
            found.append(Address(decode_words(words), "", ADDRESS.findall(words)))
        name.clear(), comment.clear(), angles.clear()

    while i < len(value) and len(found) < MAX_ADDRESSES:
        letter = value[i]
        if letter == "\\" and (quoted or depth) and i + 1 < len(value):
            i += 1
            (comment if depth else name).append(value[i])
        elif quoted:
            if letter == '"':
                quoted = False
            else:
                (name if angle is None else angle).append(letter)
        elif letter == '"' and not depth:
            quoted = True
        elif letter == "(":
            if depth:
                comment.append(letter)
            depth += 1
        elif letter == ")" and depth:
            depth -= 1
            if depth:
                comment.append(letter)
        elif depth:
            comment.append(letter)
        elif angle is not None:
            if letter == ">":
                angles.append("".join(angle))
                angle = None
            else:
                angle.append(letter)
        elif letter == "<":
            angle = []
        elif letter in ",;":
            finish()
        elif letter == ":" and "@" not in "".join(name[-300:]):  # the name of a group
            name.clear()
        else:
            name.append(letter)
        i += 1
    if angle:  # the closing > is missing
        angles.append("".join(angle))
    if len(found) < MAX_ADDRESSES:
        finish()
    return found
