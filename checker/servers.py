"""Works out which lines were written by your own mail service.

Every mail server adds its lines on top of the ones that are already there. So
the top lines come from your own service, and from some point downwards
everything was already in the email when it arrived. A sender can write
anything there, including "Authentication-Results: all checks passed".

RFC 8601 says it in section 7.1: such a line may only be believed if you know
that your own service wrote it. This file finds that point.
"""

import ipaddress
import re
from dataclasses import dataclass, field
from email.utils import parsedate_to_datetime
from datetime import timezone

from . import domains
from .headers import decode_words

MAX_HOPS = 60
MAX_RESULTS = 40

# Addresses that can't be reached from the internet. ipaddress.is_private is not
# used, because it also counts the ranges for examples, such as 192.0.2.0/24.
INSIDE = [ipaddress.ip_network(n) for n in (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "127.0.0.0/8", "169.254.0.0/16",
    "100.64.0.0/10", "::1/128", "fc00::/7", "fe80::/10", "2002:a00::/24")]
# Microsoft 365 moves email between its own servers over public addresses.
MICROSOFT = ipaddress.ip_network("2603:1000::/24")

# Lines that a receiving server writes together with its results.
WRITTEN_ON_ARRIVAL = {"received-spf", "authentication-results", "return-path", "delivered-to",
                      "x-original-to", "dkim-filter", "dmarc-filter", "arc-seal",
                      "arc-message-signature", "arc-authentication-results"}
# Other names that a service uses for its own servers.
SAME_SERVICE = {"exchangelabs.com": "outlook.com", "office365.com": "outlook.com",
                "googlemail.com": "google.com"}
# Filters that companies put in front of their mail service. Their customers also send through them.
FILTERS = {"pphosted.com", "ppe-hosted.com", "mimecast.com", "iphmx.com", "messagelabs.com",
           "barracudanetworks.com", "trendmicro.com", "trendmicro.eu", "mailcontrol.com",
           "hornetsecurity.com", "antispamcloud.com", "sophos.com", "cloudfilter.net", "ess.barracuda.com"}
# This service puts its results under its Received line, and does so for every email.
ALWAYS_WRITES = {"google.com"}
# This service wrote its results under all other lines for years.
WRITES_AT_THE_END = {"hostedemail.com"}

RESULTS = {  # RFC 8601, section 2.7, and RFC 9989, section 9.2
    "spf": {"none", "pass", "fail", "softfail", "policy", "neutral", "temperror", "permerror"},
    "dkim": {"none", "pass", "fail", "policy", "neutral", "temperror", "permerror"},
    "dmarc": {"none", "pass", "fail", "temperror", "permerror", "bestguesspass"},  # the last: Microsoft
    "arc": {"none", "pass", "fail"},
}


def owner(name):
    """The owner of a server name. All Microsoft 365 servers count as outlook.com."""
    name = domains.owner(name)
    return SAME_SERVICE.get(name, name)


@dataclass
class Hop:
    """One Received line."""
    text: str
    sender: str = ""      # the name that the sending server gave itself. It can lie.
    checked: str = ""     # the name that the receiving server looked up for it
    ip: str = ""
    by: str = ""
    time: object = None
    believed: bool = False


@dataclass
class Result:
    method: str           # spf, dkim, dmarc or arc
    result: str
    domain: str = ""
    policy: str = ""      # what the owner of the domain asked for: none, quarantine, reject


@dataclass
class ResultLine:
    text: str
    server: str           # who claims to have written it
    results: list
    place: int            # how many Received lines are above it
    near: bool            # it stands right under that Received line
    believed: bool = False


@dataclass
class Route:
    hops: list
    lines: list
    services: set = field(default_factory=set)
    entry: object = None  # the hop where the email came in from outside
    sure: str = ""        # how sure it is that the believed results are real: high or medium
    why: str = ""
    at_the_end: bool = False  # results in its name stand under all other lines

    @property
    def results(self):
        return [r for line in self.lines if line.believed for r in line.results]

    @property
    def service(self):
        return next((owner(h.by) for h in self.hops if h.believed and _is_name(h.by)), "")


def _pieces(text):
    """Splits text into words and (comments), without getting lost in nested brackets."""
    pieces, word, depth, quoted = [], [], 0, False
    for letter in text:
        if quoted:
            word.append(letter)
            quoted = letter != '"'
        elif letter == '"' and not depth:
            word.append(letter)
            quoted = True
        elif letter == "(":
            if not depth and word:
                pieces.append(("word", "".join(word)))
                word = []
            if depth:
                word.append(letter)
            depth += 1
        elif letter == ")" and depth:
            depth -= 1
            if depth:
                word.append(letter)
            else:
                pieces.append(("comment", "".join(word)))
                word = []
        elif letter.isspace() and not depth:
            if word:
                pieces.append(("word", "".join(word)))
                word = []
        else:
            word.append(letter)
    if word:
        pieces.append(("comment" if depth else "word", "".join(word)))
    return pieces


def _split_outside_quotes(text):
    parts, quoted = [""], False
    for chunk in re.split(r"([\";])", text):
        if chunk == '"':
            quoted = not quoted
        if chunk == ";" and not quoted:
            parts.append("")
        else:
            parts[-1] += chunk
    return parts


def _ip(text):
    text = text.strip("[]").lower().removeprefix("ipv6:")
    try:
        return ipaddress.ip_address(text)
    except ValueError:
        return None


def _is_name(text):
    return "." in text and _ip(text) is None


def filter_in_front(route):
    """The filter that handed the email to the mail service, or ""."""
    name = owner(route.entry.checked or route.entry.sender) if route.entry else ""
    return name if name in FILTERS else ""


def parse_hop(text):
    hop = Hop(text)
    body, _, date = text.rpartition(";")
    try:
        when = parsedate_to_datetime(date.strip()[:100])
        hop.time = when if when.tzinfo else when.replace(tzinfo=timezone.utc)
        hop.time = hop.time.astimezone(timezone.utc)
    except (ValueError, TypeError, IndexError, OverflowError, AttributeError):
        hop.time = None

    pieces = _pieces(" ".join((body or text).split()))
    words = [i for i, (kind, value) in enumerate(pieces) if kind == "word"]
    start = by = None
    for i in words:
        if pieces[i][1].lower() == "by" and (start is None or i > start + 1):
            by = i
            break
        if pieces[i][1].lower() == "from" and start is None:
            start = i
    if by is not None and by + 1 < len(pieces):
        hop.by = pieces[by + 1][1].strip("[];,").rstrip(".").lower()
    if start is None or start + 1 >= len(pieces):
        return hop

    hop.sender = pieces[start + 1][1].strip("[];,").rstrip(".").lower()
    # The server writes the real address in brackets after the name. The last one
    # counts, because a sender may have put brackets into its own name.
    for kind, value in reversed(pieces[start + 2:by]):
        found = [(w, _ip(w)) for w in value.split() if _ip(w)]
        if kind == "comment" and found:
            word, address = found[-1]
            hop.ip = str(address)
            before = value.split()[:value.split().index(word)]
            if before and _is_name(before[-1].rstrip(".")) and "forged" not in value:
                hop.checked = before[-1].rstrip(".").lower()
            elif not before and re.search(r"\bfrom \S+ \(HELO [^()\s]+\) \([^()\s]+\)", body or text, re.I) \
                    and _is_name(hop.sender):  # qmail puts the looked-up name first
                hop.checked = hop.sender
            break
    if not hop.ip and _ip(pieces[start + 1][1]):
        hop.ip = str(_ip(pieces[start + 1][1]))
    return hop


def _is_inside(ip):
    address = ipaddress.ip_address(ip)
    return any(address in net for net in INSIDE if net.version == address.version)


def is_outside(text):
    """True for a number that is an address on the internet, also in the forms that hide it."""
    try:
        if re.fullmatch(r"\d{8,10}|0x[0-9a-f]{1,8}", text):
            address = ipaddress.ip_address(int(text, 0))
        else:
            address = ipaddress.ip_address(text.strip("[]"))
    except ValueError:
        return False
    return not _is_inside(str(address)) and not address.is_unspecified


def _from_outside(hop, services):
    """Did the server that wrote this line get the email from a stranger?"""
    if not hop.sender and not hop.ip:
        return bool(re.match(r"\s*from\b", hop.text, re.I))  # a form that can't be read
    if hop.ip:
        address = ipaddress.ip_address(hop.ip)
        if _is_inside(hop.ip):
            return False
        if hop.checked and owner(hop.checked) in services:
            return False
        return not (address.version == 6 and address in MICROSOFT
                    and owner(hop.sender) == "outlook.com" and "outlook.com" in services)
    return owner(hop.sender) not in services


def parse_results(text):
    """Reads one Authentication-Results line. Returns (server, results)."""
    if text.startswith("=?"):  # Microsoft does this if a name has letters from elsewhere
        text = decode_words(text)
    segments, words, comments = [], [], []
    for kind, value in _pieces(" ".join(text.split())):
        if kind == "comment":
            comments.append(value)
            continue
        for n, piece in enumerate(_split_outside_quotes(value)):
            if n:
                segments.append((" ".join(words), " ".join(comments)))
                words, comments = [], []
            if piece:
                words.append(piece)
    segments.append((" ".join(words), " ".join(comments)))

    server = ""
    if "=" not in segments[0][0]:  # Microsoft leaves the name out
        server = (segments.pop(0)[0].split() or [""])[0].lower()
    results = []
    for words, comments in segments[:MAX_RESULTS]:
        words = re.sub(r"\s*([=./])\s*", r"\1", words)
        match = re.match(r"([\w-]+)(?:/\d+)?=([\w-]+)", words)
        if not match:
            continue
        method, result = match[1].lower(), match[2].lower()
        if result not in RESULTS.get(method, ()):
            continue  # RFC 8601, section 4.1: ignore what isn't in the official list
        facts = {k.lower(): v.strip('"').lower() for k, v in
                 re.findall(r"([\w-]+(?:\.[\w-]+)?)=(\"[^\"]*\"|\S+)", words[match.end():])}
        keys = {"spf": ("smtp.mailfrom",), "dkim": ("header.d", "header.i"),
                "dmarc": ("header.from",)}.get(method, ())
        domain = next((facts[k] for k in keys if facts.get(k)), "").rpartition("@")[2]
        policy = ""
        if method == "dmarc":
            wish = re.search(r"\bp=(none|quarantine|reject)\b", comments, re.I)
            action = facts.get("action", "")
            if wish:
                policy = wish[1].lower()
            elif "reject" in action:
                policy = "reject"
            elif "quarantine" in action:
                policy = "quarantine"
        results.append(Result(method, result, "" if domain == "none" else domain.rstrip("."), policy))
    return server, results


def trace(mail, trusted=()):
    """Follows the Received lines from the top, and marks what can be believed."""
    trusted = {owner(t.lower()) for t in trusted}
    route = _trace(mail, trusted)
    if any(r.method in ("dmarc", "spf") and r.result in ("fail", "softfail") for r in route.results):
        for number, hop in enumerate(route.hops):
            if hop.believed and owner(hop.checked or hop.sender) in trusted and owner(hop.by) not in trusted:
                # Your mail service checked the filter in front of it, not the sender.
                # So what the filter itself found counts.
                return _trace(mail, trusted, number + 1)
    return route


def _trace(mail, trusted, start=0):
    """start: the results above this place are ignored, and there only the filter's own count."""
    hops, lines, clean = [], [], True
    for header in mail.headers:
        if header.name == "received":
            if len(hops) >= MAX_HOPS:
                break
            hops.append(parse_hop(header.value))
            clean = True
        elif header.name == "authentication-results" and len(lines) < MAX_RESULTS:
            server, results = parse_results(header.value)
            lines.append(ResultLine(header.value, server, results, len(hops), clean))
        elif header.name not in WRITTEN_ON_ARRIVAL and not header.name.startswith("x-"):
            clean = False
    route = Route(hops, lines, set(trusted))

    def believe(place, by_name):
        """Believes the lines in one place, if they hold a result.

        A copy from the sender always ends up under the real one. So under a line where
        a sender's lines can follow, each check counts only once, from the top.
        """
        chosen = [line for line in lines if line.place == place and line.results
                  and (place > start or not start or place == start and owner(line.server) in trusted)
                  and (not by_name or (line.near and line.server
                                       and owner(line.server) in route.services))]
        if by_name:
            seen = set()
            for line in chosen:
                line.results = [r for r in line.results if r.method not in seen]
                seen |= {r.method for r in line.results}
                if owner(line.server) in ALWAYS_WRITES:  # one line with everything
                    chosen = [line]
                    break
            chosen = [line for line in chosen if line.results]
        for line in chosen:
            line.believed = True
        return chosen

    if not hops:  # pasted without the Received lines
        if trusted and believe(0, by_name=True):
            route.sure = "medium"
            route.why = "You named this service, but the lines that show the email's route are missing."
        return route

    done = bool(believe(0, by_name=False))
    if done:
        route.sure = "high"
        route.why = "They stand above every server line, so your own mail service wrote them."
    for number, hop in enumerate(hops):
        hop.believed = True
        if _is_name(hop.by):
            route.services.add(owner(hop.by))
        outside = _from_outside(hop, route.services)
        same_server = False
        if not done:
            chosen = believe(number + 1, by_name=outside)
            if chosen:
                done = True
                same_server = any(line.server == hop.by for line in chosen)
                known = {owner(line.server) for line in chosen} & (ALWAYS_WRITES | trusted)
                route.sure = "high" if known or not outside else "medium"
                route.why = (
                    "They stand where your mail service writes them, and carry its name." if known else
                    "They stand between two lines of your own mail service." if not outside else
                    "They stand where your mail service writes them, and carry its name. A careless "
                    "service could let a copy from the sender through, so this isn't certain.")
        # Gmail to Gmail: the other server is Google's too, but the check was done here.
        if outside or (same_server and hop.ip and not _is_inside(hop.ip)):
            route.entry = hop
            break
    last = next((line for line in reversed(lines) if line.results), None)
    if not done and last and owner(last.server) in route.services:
        route.at_the_end = not last.near and last.place == len(hops)
        if route.at_the_end and owner(last.server) in WRITES_AT_THE_END:
            last.believed = True
            route.sure = "medium"
            route.why = ("They stand at the very end, where this mail service writes them. If it left "
                         "none, the sender could have written them.")
    return route
