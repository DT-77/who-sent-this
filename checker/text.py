"""Reads the text, the links and the names of the files, without opening any of them.

Everything is only taken apart as text. No link is followed, no file is unpacked,
and nothing is saved.
"""

import base64
import binascii
import quopri
import re
from dataclasses import dataclass, field
from html import unescape
from urllib.parse import unquote

from .headers import decode_words

MAX_PARTS = 100
MAX_DEPTH = 8
MAX_TEXT = 1024 * 1024  # of one part
MAX_LINKS = 300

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


@dataclass
class Body:
    text: str = ""
    links: list = field(default_factory=list)
    files: list = field(default_factory=list)   # names only
    inside: list = field(default_factory=list)  # whole emails that are attached, as bytes
    form: bool = False    # it asks for something right in the email


def read(data):
    """Takes the whole email, as bytes."""
    body = Body()
    texts = []
    _part(re.sub(rb"\r\n?", b"\n", data), 0, [MAX_PARTS], body, texts)
    body.text = " ".join(" ".join(texts).split())[:MAX_TEXT]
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
    if main not in ("text/plain", "text/html") or place.lower().startswith("attachment"):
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
        for hit in IN_TEXT.finditer(text):
            if len(body.links) >= MAX_LINKS:
                break
            _keep(hit[0], "", body)


def _decode(content, way):
    if way == "base64":
        letters = re.sub(rb"[^A-Za-z0-9+/]", b"", content)
        try:
            return base64.b64decode(letters[:len(letters) // 4 * 4])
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


def _without_tags(page):
    """Most tags end a word, but www.<b>northbank</b>.example is one name."""
    return unescape(TAG.sub(lambda t: "" if INLINE.match(t[0]) else " ", page))


def _keep(url, label, body):
    link = _open_up(url, label)
    if link and link not in body.links:
        body.links.append(link)


def _open_up(url, label="", depth=0):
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
        if host.endswith("safelinks.protection.outlook.com"):
            real = re.search(r"[?&]url=([^&]+)", rest, re.I)
            real = real and unquote(real[1])
        elif host == "urldefense.com" or host == "urldefense.proofpoint.com":
            new = re.search(r"/v3/__(.+?)__;", rest)
            old = re.search(r"[?&]u=([^&]+)", rest)
            real = new[1] if new else unquote(old[1].replace("-", "%").replace("_", "/")) if old else ""
        elif re.fullmatch(r"(www\.)?google\.[a-z.]{2,6}", host):
            real = re.search(r"^[/\\]+url\?(?:[^#]*&)?(?:q|url)=(https?[^&]+)", rest, re.I)
            real = real and unquote(real[1])
        if real:
            return _open_up(real, label, depth + 1) or Link(host, label)
    if not host or len(host) > 255:
        return None
    return Link(host, label, unquote(front)[:100] if at else "")
