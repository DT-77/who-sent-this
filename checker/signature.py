"""Checks the DKIM signatures of an email without any outside package.

A mail service signs an email with a secret key, and puts the public key into DNS.
If the signature fits, the owner of that name signed exactly this email. It then
doesn't matter who wrote the other lines, or who saved the file.

RFC 6376 has the rules, RFC 8301 forbids old and short keys, and RFC 8463 adds Ed25519.
"""

import base64
import binascii
import hashlib
import re
import time
from dataclasses import dataclass

MAX_SIGNATURES = 5
MAX_FIELDS = 500
MAX_TOP = 256 * 1024

# What can come out. Only GOOD proves something.
GOOD = "good"
CHANGED = "changed"      # the signed lines or the text are different now
TEXT_ONLY = "text"       # the signed lines are right, but the text is different or missing
PART_ONLY = "part"       # it covers only the start of the text (l=), so anyone could add more
NO_KEY = "no key"        # the owner has taken the key away, as many do after some months
EXPIRED = "expired"
BROKEN = "broken"        # can't be read, or uses something that is forbidden today
OFFLINE = "offline"      # the key could not be asked for


@dataclass
class Signature:
    domain: str
    result: str
    selector: str = ""


def check(data, ask, now=None):
    """Checks all signatures. ask(name) returns the TXT texts in DNS, or None if it can't ask."""
    data = re.sub(rb"\r?\n", b"\r\n", data)
    top, _, body = data.partition(b"\r\n\r\n")
    if len(top) > MAX_TOP:
        return []
    if top.startswith(b"From "):  # first line of an mbox file
        top = top.partition(b"\r\n")[2]
    fields = []
    for line in top.split(b"\r\n"):
        if line[:1] in (b" ", b"\t") and fields:
            fields[-1].append(line)
        elif len(fields) < MAX_FIELDS:
            fields.append([line])
    fields = [b"\r\n".join(lines) + b"\r\n" for lines in fields]
    found = [f for f in fields if _name(f) == b"dkim-signature"][:MAX_SIGNATURES]
    bodies = {}  # the text in the two forms that can be signed

    def body_in(way):
        if way not in bodies:
            bodies[way] = _body(body, way)
        return bodies[way]

    return [_check_one(f, fields, body_in, ask, time.time() if now is None else now) for f in found]


def _name(field):
    return field.partition(b":")[0].strip().lower()


def _tags(text):
    tags = {}
    for piece in text.split(";"):
        key, equals, value = piece.partition("=")
        if equals:
            tags.setdefault(key.strip(), value.strip())
    return tags


def _relaxed(field):
    name, _, value = field.partition(b":")
    value = re.sub(rb"[ \t]+", b" ", value.replace(b"\r\n", b"")).strip(b" \t")
    return name.strip().lower() + b":" + value + b"\r\n"


def _body(body, way):
    if way == "relaxed":
        body = re.sub(rb"[ \t]+", b" ", body).replace(b" \r\n", b"\r\n").removesuffix(b" ")
    end = len(body)
    while body.endswith(b"\r\n", 0, end):  # empty lines at the end don't count
        end -= 2
    body = body[:end]
    if way == "relaxed" and not body:
        return b""
    return body + b"\r\n"


def _check_one(field, fields, body_in, ask, now):
    text = field.partition(b":")[2].decode("latin-1")
    tags = _tags(text)
    domain = re.sub(r"\s", "", tags.get("d", "")).lower().rstrip(".")
    selector = re.sub(r"\s", "", tags.get("s", "")).lower()
    done = lambda result: Signature(domain, result, selector)
    names = [n.strip().lower() for n in re.sub(r"\s", "", tags.get("h", "")).split(":")]
    identity = re.sub(r"\s", "", tags.get("i", "@" + domain)).lower().rpartition("@")[2]
    way, _, body_way = re.sub(r"\s", "", tags.get("c", "simple/simple")).lower().partition("/")
    body_way = body_way or "simple"
    kind = re.sub(r"\s", "", tags.get("a", "")).lower()
    try:
        signed = base64.b64decode(re.sub(r"\s", "", tags.get("b", "")), validate=True)
        expected = base64.b64decode(re.sub(r"\s", "", tags.get("bh", "")), validate=True)
    except (binascii.Error, ValueError):
        return done(BROKEN)
    if not re.fullmatch(r"[a-z0-9_-]+(\.[a-z0-9_-]+)+", domain) or not re.fullmatch(r"[a-z0-9._-]+", selector) \
            or tags.get("v") != "1" or "from" not in names or len(names) > MAX_FIELDS or not signed \
            or not {way, body_way} <= {"simple", "relaxed"} \
            or not (identity == domain or identity.endswith("." + domain)) \
            or kind not in ("rsa-sha256", "ed25519-sha256"):  # rsa-sha1: RFC 8301, section 3.1
        return done(BROKEN)

    whole = body_in(body_way)
    size = tags.get("l", "")
    if size and not re.fullmatch(r"\d{1,12}", size):
        return done(BROKEN)
    covered = whole[:int(size)] if size else whole
    body_fits = hashlib.sha256(covered).digest() == expected

    # The signed lines, from the bottom up if one name is there more than once.
    pool = {}
    for f in fields:
        pool.setdefault(_name(f), []).append(f)
    parts = []
    for name in names:
        line = pool.get(name.encode("latin-1", "replace"))
        if line:
            parts.append(line.pop())
    own = re.sub(rb"((?:^|;)[ \t\r\n]*b[ \t\r\n]*=)[^;]*", rb"\1", field.partition(b":")[2], count=1)
    own = field.partition(b":")[0] + b":" + own
    if not own.endswith(b"\r\n"):  # b= was the last part, and its line end went with it
        own += b"\r\n"
    message = b"".join(p if way == "simple" else _relaxed(p) for p in parts)
    message += (own if way == "simple" else _relaxed(own))[:-2]

    answers = ask(f"{selector}._domainkey.{domain}")
    if answers is None:
        return done(OFFLINE)
    result = NO_KEY
    for answer in answers[:3]:
        key = _tags(answer)
        if key.get("v", "DKIM1") != "DKIM1" or not key.get("p"):
            continue
        if (key.get("k") or "rsa").lower() != kind.partition("-")[0]:
            continue
        if "s" in key.get("t", "").split(":") and identity != domain:
            continue
        try:
            raw = base64.b64decode(re.sub(r"\s", "", key["p"]), validate=True)
        except (binascii.Error, ValueError):
            continue
        digest = hashlib.sha256(message).digest()
        fits = _rsa(raw, signed, digest) if kind.startswith("rsa") else _ed25519(raw, signed, digest)
        if not fits:
            result = CHANGED
            continue
        if not body_fits:
            return done(TEXT_ONLY)
        if size and len(whole) > int(size):
            return done(PART_ONLY)
        ends = tags.get("x", "")
        return done(EXPIRED if re.fullmatch(r"\d{1,12}", ends) and int(ends) < now else GOOD)
    return done(result)


# --- RSA ---------------------------------------------------------------------

SHA256_MARK = bytes.fromhex("3031300d060960864801650304020105000420")


def _der(data, at=0):
    """Reads one ASN.1 value. Returns (type, content, place after it)."""
    kind, size, at = data[at], data[at + 1], at + 2
    if size & 0x80:
        count = size & 0x7F
        if not 1 <= count <= 3:
            raise ValueError
        size, at = int.from_bytes(data[at:at + count], "big"), at + count
    if at + size > len(data):
        raise ValueError
    return kind, data[at:at + size], at + size


def _rsa_key(raw):
    kind, inside, _ = _der(raw)
    first, content, after = _der(inside)
    if first == 0x30:  # the usual wrapping, with the kind of key in front
        _, bits, _ = _der(inside, after)
        _, inside, _ = _der(bits[1:])
        first, content, after = _der(inside)
    second, exponent, _ = _der(inside, after)
    if kind != 0x30 or first != 2 or second != 2:
        raise ValueError
    return int.from_bytes(content, "big"), int.from_bytes(exponent, "big")


def _rsa(raw, signed, digest):
    try:
        n, e = _rsa_key(raw)
    except (ValueError, IndexError):
        return False
    size = (n.bit_length() + 7) // 8
    # RFC 8301, section 3.2: keys under 1024 bits don't count. The upper limits stop slow keys.
    if not 1024 <= n.bit_length() <= 8192 or not 3 <= e < 2 ** 33 or len(signed) > size:
        return False
    s = int.from_bytes(signed, "big")
    if s >= n:
        return False
    tail = SHA256_MARK + digest
    return pow(s, e, n).to_bytes(size, "big") == \
        b"\x00\x01" + b"\xff" * (size - len(tail) - 3) + b"\x00" + tail


# --- Ed25519, after the example in RFC 8032, section 6 -------------------------

P = 2 ** 255 - 19
ORDER = 2 ** 252 + 27742317777372353535851937790883648493
D = -121665 * pow(121666, P - 2, P) % P
ROOT = pow(2, (P - 1) // 4, P)


def _add(a, b):
    w, x = (a[1] - a[0]) * (b[1] - b[0]) % P, (a[1] + a[0]) * (b[1] + b[0]) % P
    y, z = 2 * a[3] * b[3] * D % P, 2 * a[2] * b[2] % P
    e, f, g, h = x - w, z - y, z + y, x + w
    return e * f % P, g * h % P, f * g % P, e * h % P


def _times(number, point):
    out = (0, 1, 1, 0)
    while number:
        if number & 1:
            out = _add(out, point)
        point, number = _add(point, point), number >> 1
    return out


def _point(data):
    y = int.from_bytes(data, "little")
    sign, y = y >> 255, y & (1 << 255) - 1
    if y >= P:
        return None
    square = (y * y - 1) * pow(D * y * y + 1, P - 2, P) % P
    x = pow(square, (P + 3) // 8, P)
    if (x * x - square) % P:
        x = x * ROOT % P
    if (x * x - square) % P or (not x and sign):
        return None
    if x & 1 != sign:
        x = P - x
    return x, y, 1, x * y % P


BASE = _point((4 * pow(5, P - 2, P) % P).to_bytes(32, "little"))


def _ed25519(key, signed, message):
    if len(key) != 32 or len(signed) != 64:
        return False
    a, r = _point(key), _point(signed[:32])
    s = int.from_bytes(signed[32:], "little")
    if not a or not r or s >= ORDER:
        return False
    h = int.from_bytes(hashlib.sha512(signed[:32] + key + message).digest(), "little") % ORDER
    left, right = _times(s, BASE), _add(r, _times(h, a))
    return not ((left[0] * right[2] - right[0] * left[2]) % P or (left[1] * right[2] - right[1] * left[2]) % P)
