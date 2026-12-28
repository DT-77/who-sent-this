"""Reads the text, the links and the files, without opening any of them.

Everything is only searched as data in memory. No link is followed, no picture is
loaded from the internet, and nothing is saved or started.
"""

import base64
import binascii
import quopri
import re
from dataclasses import dataclass, field
from html import unescape
from urllib.parse import unquote

from . import files, outlook
from .headers import decode_words

MAX_PARTS = 100
MAX_DEPTH = 8
MAX_TEXT = 1024 * 1024  # of one part
MAX_LINKS = 300
MAX_ATTACHED = 10 * 1024 * 1024

# Filters, search engines and social sites that put the real link inside their own.
AROUND_LINKS = re.compile(r"(?:.*\.)?(?:safelinks\.protection\.outlook\.com|cudasvc\.com|protection\.sophos\.com|"
                          r"trendmicro\.com|clicktime\.symantec\.com|mimecastprotect\.com|secure-web\.cisco\.com|"
                          r"l\.(?:facebook|instagram)\.com|(?:www\.)?linkedin\.com|(?:www\.)?youtube\.com|vk\.com|"
                          r"slack-redir\.net|(?:www\.)?google\.[a-z.]{2,6}|googleadservices\.com|deref-gmx\.net|awstrack\.me|doubleclick\.net|(?:www\.)?bing\.com)")

TAG = re.compile(r"<[^<>]{0,4000}>")
LINK = re.compile(r"<(?:a|area|form)\s[^<>]{0,4000}>", re.I)
TARGET = re.compile(r"\b(?:href|action)\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s>]+))", re.I)
IN_TEXT = re.compile(r"\bhttps?://[^\s<>\"']{1,2000}", re.I)
INLINE = re.compile(r"</?(?:b|i|u|span|font|strong|em|wbr)\b", re.I)
UNSEEN = re.compile(r"<(style|script|title|head)\b", re.I)


@dataclass
class Link:
    host: str        # the server that it opens, in small letters
    label: str = ""  # the text that you see
    fake_front: str = ""  # https://this-part@the-real-server
    place: str = ""       # "in the PDF", or nothing if it's in the email itself

    def where(self):
        return f"{self.host}, {self.place}" if self.place else self.host


@dataclass
class Body:
    text: str = ""
    links: list = field(default_factory=list)
    files: list = field(default_factory=list)   # names only
    inside: list = field(default_factory=list)  # whole emails that are attached, as bytes
    form: bool = False    # it asks for something right in the email
    found: object = None  # what came out of the files, a files.Found


def read(data):
    """Takes the whole email, as bytes."""
    body = Body(found=files.Found())
    texts = []
    _part(re.sub(rb"\r\n?", b"\n", data), 0, [MAX_PARTS], body, texts)
    body.text = " ".join(" ".join(texts).split())[:MAX_TEXT]
    for url, place in body.found.links:
        _keep(url, "", body, place)
    return body


def _values(top):
    """The headers of one part that matter here."""
    found = {}
    for line in re.sub(rb"\n[ \t]+", b" ", top[:65536]).split(b"\n"):
        name, colon, value = line.partition(b":")
        name = name.strip().lower().decode("latin-1")
        if colon and name in ("content-type", "content-transfer-encoding", "content-disposition"):
            found.setdefault(name, value.strip().decode("latin-1")[:4000])
    return found


def _setting(value, name):
    """boundary="abc" -> abc. Also the form that cuts long file names into pieces."""
    hit = re.search(rf";\s*{name}\s*=\s*(?:\"([^\"]*)\"|([^\s;]+))", value, re.I)
    if hit:
        return hit[1] if hit[1] is not None else hit[2]
    pieces = re.findall(rf";\s*{name}\*(?:(\d{{1,2}})\*?)?\*?=\s*(?:\"([^\"]*)\"|([^\s;]+))", value, re.I)
    whole = "".join(a or b for _, a, b in sorted(pieces, key=lambda p: int(p[0] or 0)))
    return unquote(re.sub(r"^[\w-]*'[\w-]*'", "", whole))


def _part(data, depth, left, body, texts):
    if left[0] <= 0 or depth > MAX_DEPTH:
        return
    left[0] -= 1
    data = data.lstrip(b"\n") if not depth else data
    if data.startswith(b"\n"):
        top, content = b"", data[1:]
    else:
        top, _, content = data.partition(b"\n\n")
    values = _values(top)
    kind = values.get("content-type", "text/plain")
    main = kind.partition(";")[0].strip().lower()
    place = values.get("content-disposition", "")
    name = decode_words(_setting(place, "filename") or _setting(kind, "name"))

    if main.startswith("multipart/"):
        mark = _setting(kind, "boundary").encode("latin-1", "replace")
        if mark:
            for piece in (b"\n" + content).split(b"\n--" + mark)[1:]:
                if piece.startswith(b"--"):
                    break
                _part(piece.partition(b"\n")[2], depth + 1, left, body, texts)
        return
    if name:
        body.files.append(name[:200])
    way = values.get("content-transfer-encoding", "").strip().lower()
    if main == "message/rfc822":
        body.inside.append(_decode(content, way) if way in ("base64", "quoted-printable") else content)
        return
    attached = place.lower().startswith("attachment")
    page = main == "text/html" or re.search(r"\.(?:html?|xht(?:ml)?|svg)$", name, re.I)
    if main not in ("text/plain", "text/html") or attached:
        if len(content) < MAX_ATTACHED * 1.4:
            data = _decode(content, way)
            if data.startswith(outlook.MAGIC) and name.lower().endswith(".msg"):
                try:
                    body.inside.append(outlook.convert(data))
                except outlook.Damaged:
                    pass
                return
            files.look(name, main, data, body.found)
            if page:  # a web page as a file: its links count, its text doesn't
                hidden = Body()
                _html(data[:MAX_TEXT].decode("utf-8", "replace"), hidden, [])
                body.found.links += [("https://" + link.host, "in the attached page") for link in hidden.links[:50]]
        return
    content = _decode(content[:2 * MAX_TEXT], way)[:MAX_TEXT]
    try:
        text = content.decode(_setting(kind, "charset") or "utf-8", "replace")
    except (LookupError, ValueError):
        text = content.decode("latin-1")
    if main == "text/html":
        _html(text, body, texts)
    else:
        texts.append(text)
        body.found.drawn(text)
        for hit in IN_TEXT.finditer(text):
            if len(body.links) >= MAX_LINKS:
                break
            _keep(hit[0], "", body)


def _decode(content, way):
    if way == "base64":
        letters = re.sub(rb"[^A-Za-z0-9+/]", b"", content)
        try:
            letters = letters[:-1] if len(letters) % 4 == 1 else letters
            return base64.b64decode(letters + b"=" * (-len(letters) % 4))
        except (binascii.Error, ValueError):
            return b""
    return quopri.decodestring(content) if way == "quoted-printable" else content


def _html(page, body, texts):
    # Text that no reader sees.
    small = page.lower()
    small = small if len(small) == len(page) else page  # a few letters get longer
    out, at = [], 0
    while (hit := UNSEEN.search(page, at)):
        out.append(page[at:hit.start()])
        end = small.find(f"</{hit[1].lower()}", hit.end()) if len(out) < 200 else -1
        if end < 0:
            at = hit.end()
            break
        at = end
    seen = "".join(out) + page[at:]
    for hit in LINK.finditer(seen):
        if len(body.links) >= MAX_LINKS:
            break
        target = TARGET.search(hit[0])
        if hit[0][:5].lower() == "<form":
            body.form = True
        if target:
            end = seen.find("</a", hit.end(), hit.end() + 5000)
            label = seen[hit.end():end] if end > 0 else ""
            _keep(unescape(next(t for t in target.groups() if t is not None)),
                  " ".join(_without_tags(label).split())[:300], body)
    texts.append(_without_tags(seen))
    if not body.found:
        return
    if "\u2588" in seen:
        body.found.drawn(_without_tags(re.sub(r"<(?:br|/div|/p|/tr)\b[^<>]{0,200}>", "\n", seen)))
    for hit in re.finditer(r"data:image/[\w.+-]{1,20};base64,([A-Za-z0-9+/=\s%]{100,})", page):
        body.found.picture(_decode(unquote(hit[1]).encode("latin-1", "replace"), "base64"))


def _without_tags(page):
    """Most tags end a word, but www.<b>northbank</b>.example is one name."""
    return unescape(TAG.sub(lambda t: "" if INLINE.match(t[0]) else " ", page))


def _keep(url, label, body, place=""):
    link = open_up(url, label)
    if link:
        link.place = place
    if link and link not in body.links:
        body.links.append(link)


def _inside(rest):
    """/url?q=https%3A%2F%2Fshop.example%2F -> https://shop.example/"""
    hit = re.search(r"[?&](?:url|u|q|a|to|adurl|d|domain|event|redirect_?u[rl][il])=((?:https?(?::|%3A)|a1aHR0c|aHR0c|[\w-]+\.)[^&#]+)", rest, re.I)
    if not hit:
        hit = re.search(r"/(https?(?:%3A|:)%2F[^&#?/]+)", rest, re.I)  # Cisco and Amazon
        return unquote(hit[1]) if hit else ""
    value = hit[1]
    if value.startswith(("a1aHR0c", "aHR0c")):  # the same link in other letters
        letters = value.removeprefix("a1").replace("-", "+").replace("_", "/")
        return _decode(letters.encode("latin-1", "replace"), "base64").decode("utf-8", "replace")
    value = unquote(value)
    if re.match(r"https?:", value, re.I):
        return value
    return "https://" + value if re.search(r"[?&](?:d|domain)=", hit[0], re.I) and re.fullmatch(r"[\w-]+(\.[\w-]+)+", value) else ""


def open_up(url, label="", depth=0):
    """Finds the server that a link leads to, the way a browser does it."""
    url = re.sub(r"[\t\r\n]", "", url).strip()[:8000]
    hit = re.match(r"https?:[/\\]*([^/\\?#]*)([^#]*)", url, re.I)
    if not hit:
        return None
    front, at, host = hit[1].rpartition("@")
    host = re.sub(r":\d*$", "", unquote(host)).strip().lower().rstrip(".")
    rest = hit[2]
    if depth < 3:  # filters and Google put the real link inside another one
        real = ""
        if host == "urldefense.com" or host == "urldefense.proofpoint.com":
            new = re.search(r"/v3/__(.+?)__;", rest)
            old = re.search(r"[?&]u=([^&]+)", rest)
            real = new[1] if new else unquote(old[1].replace("-", "%").replace("_", "/")) if old else ""
        elif AROUND_LINKS.fullmatch(host):
            real = _inside(rest)
        if real:
            return open_up(real, label, depth + 1) or Link(host, label)
    if not host or len(host) > 255:
        return None
    return Link(host, label, unquote(front)[:100] if at else "")
