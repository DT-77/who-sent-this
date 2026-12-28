"""Turns what was read into findings in plain words, and one answer."""

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, timedelta, timezone
from email.utils import parsedate_to_datetime

from . import asks, domains, outlook, people as folk, servers, signature
from . import text as texts
from .domains import foreign_letters, is_free_mail, lookalike, owner, readable, same_owner, shown
from .headers import MAX_BYTES, addresses, decode_words, parse, show

STRONG, WEAK, GOOD, NOTE = "strong", "weak", "good", "note"

HEADLINES = {
    "fake": "This sender looks fake",
    "careful": "Be careful with this sender",
    "unknown": "I can't tell who sent this",
    "clear": "The address is real. The email can still be a scam",
}
# Names of companies that are also everyday words, as in "Front Office".
EVERYDAY = {"office", "booking", "chase", "discover", "indeed", "zoom"}
# These count if they are the whole name, as in "Booking". A lot of small firms write as "Office".
WHOLE_NAME = EVERYDAY - {"office"}
# Endings that companies and home networks use inside. They don't exist on the internet.
INSIDE_ONLY = {"local", "localdomain", "localhost", "lan", "internal", "intranet", "corp", "home"}
TITLES = {"mr", "mrs", "ms", "dr", "prof", "st", "no"}
# Lines in which Microsoft and SpamAssassin say that an email is spam. SCL goes up to 9, spam starts at 5.
SPAM_LINES = [
    ("x-forefront-antispam-report", r"\bSCL:[5-9]\b|\bCAT:(H?PHI?SH|H?SPM|SPOOF|MALW|[DUBG]IMP)\b"),
    ("x-ms-exchange-organization-scl", r"^\s*[5-9]\s*$"),
    ("x-spam-flag", r"^\s*yes\b"),
    ("x-spam-status", r"^\s*yes\b"),
]
# Files that start a program, or can hide one.
PROGRAM = r"exe|scr|com|pif|bat|cmd|ps1|vb[se]?|jse?|ws[fh]|hta|lnk|msi|jar|cpl|reg|chm"
PAGE_OR_DISK = r"html?|shtml?|xhtml|svg|mht|iso|img|vhdx?|one|docm|xlsm|pptm|xlam|ace"
NEW_NAME = 180  # days
OLD_LISTS = 400
# Programmers link to these all the time, and hardly any scam did in the test.
CODE_PLACES = {"github.io", "githubusercontent.com", "gitlab.io", "readthedocs.io", "withgoogle.com"}
# Nearly every newsletter has links to its own page there, and counts the clicks.
FOLLOW_US = {"facebook.com", "instagram.com", "linkedin.com", "telegram.org", "whatsapp.com"}
TODO = {
    "fake": [
        "Don't answer, don't open links or files in it, and don't call numbers from it.",
        "If it could be real, ask the sender another way: type their website yourself, or "
        "call a number that you already had.",
        "Report it. At work, send it to your security team as an attachment, so the hidden "
        "lines stay in it.",
    ],
    "careful": [
        "Read the reasons. If one of them explains this email, it may be fine.",
        "Does it want money, a password or a fast answer? Then ask the sender another way "
        "first, such as a number that you already had.",
    ],
    "unknown": [
        "Treat it as unproven. If it wants something from you, ask the sender another way, "
        "such as a number that you already had.",
        "Did somebody forward it to you, or is this only a part of the lines? Then save it "
        "again from the mailbox where it first arrived.",
    ],
    "clear": [
        "Check that the address is really the one you expect, letter by letter.",
        "If it wants money, a password or a fast answer, still ask the sender another way. "
        "The account could be stolen.",
    ],
}
LIMITS = [
    "A pass doesn't prove that an email is safe. Scammers can own an address, set it up "
    "correctly and pass every check, and real accounts get stolen.",
    "A fail doesn't prove that it's fake. Forwarding, mailing lists and wrong settings "
    "break these checks too.",
    "Links and files were only searched as data. Nothing was opened, so nobody knows what waits behind a link.",
]
NO_TEXT = "Only the hidden lines at the top were read. The text, links and files were not."


@dataclass
class Finding:
    strength: str
    title: str
    text: str
    maybe: str = ""      # an honest reason why this could happen
    proof: list = field(default_factory=list)
    identity: bool = False  # it is about who the sender claims to be


@dataclass
class Report:
    answer: str          # fake, careful, unknown or clear
    sure: str
    sure_why: str
    findings: list
    route: object
    sender: str
    sender_name: str
    subject: str
    date: str
    limits: list = field(default_factory=lambda: list(LIMITS))
    asked: object = None  # the names that public services were asked about, or None if offline
    todo: list = field(default_factory=list)  # what to do now, the most important first

    @property
    def headline(self):
        return HEADLINES[self.answer]

    def of(self, *strengths):
        return [f for f in self.findings if f.strength in strengths]


def check(mail, known=(), trusted=(), raw=None, online=None, before=None, people=None):
    """raw is the whole email as bytes, online an Online, before an earlier Email from the
    sender, and people a People, with the ones that you deal with."""
    route = servers.trace(mail, trusted)
    case = _Case(mail, route, [k.lower() for k in known], raw, online, people)
    case.filter_in_front(trusted)
    case.sender()
    case.results()
    case.signatures()
    case.microsoft_customer()
    case.lookalikes()
    case.shown_name()
    case.contacts()
    case.reply_to()
    case.pairs()
    if case.bare:
        case.add(NOTE, "Outlook didn't keep the hidden lines",
                 "They show the route and the checks. They are missing in emails that you wrote yourself, and in many "
                 "that stayed inside one company.")
    case.subject()
    case.filters()
    case.route_clues()
    others = len(case.findings)
    case.text()
    case.wants()
    case.in_text = case.findings[others:]
    case.ages()
    if before:
        case.compare(before)
    made = domains.lists_from()
    if made and (date.today() - made).days > OLD_LISTS:
        case.add(NOTE, "The lists of this tool are old",
                 f"They are from {made:%B %Y}, so new companies are missing. Run update_lists.py, or get a new version.")
    return case.report()


def read(data, **options):
    """Checks a whole email, given as bytes."""
    return check(parse(data[:MAX_BYTES], cut=len(data) > MAX_BYTES), raw=data, **options)


class _Case:
    def __init__(self, mail, route, known, raw=None, online=None, people=None):
        self.mail, self.route, self.known, self.raw, self.online = mail, route, known, raw, online
        self.people = people or folk.People()
        self.todo = []             # advice for this email only
        self.body = texts.read(raw) if raw else None
        self.bare = isinstance(raw, outlook.FromOutlook) and not raw.complete
        if self.body and not (self.body.text or self.body.links or self.body.files or self.body.inside):
            self.body = None       # only headers
        self.accounts = []         # Microsoft accounts that signed it, if nobody else fits
        self.findings = []
        self.signed = False        # this tool checked the signature itself
        self.in_text = []          # the findings about the text, the links and the files
        self.wants_money = False
        self.state = "unchecked"   # confirmed, failed, other or unchecked
        self.helper = ""           # a mailing list or forwarder that can be proven
        froms = [a for value in mail.all("from") for a in addresses(value)]
        self.froms = froms
        self.address = froms[0] if froms else None
        self.domain = self.address.domain if self.address else ""

    def add(self, strength, title, text, maybe="", proof=(), identity=False):
        # Everything passes through show(), because names from the email can be anywhere in it.
        self.findings.append(Finding(strength, show(title, 200), show(text, 1500), show(maybe, 1000),
                                     [show(p, 600) for p in proof], identity))

    def drop(self, *titles):
        """Takes findings back, because a better check has answered the question."""
        self.findings = [f for f in self.findings if not f.title.startswith(titles)]

    def filter_in_front(self, trusted):
        """Asks DNS if the filter belongs to the receiver. If so, the real sender stands before it."""
        name = servers.filter_in_front(self.route)
        if name and self.online:
            for mine in {owner(d) for d in self._receivers()}:
                if any(servers.owner(s) == name for s in self.online.mail_servers(mine)):
                    self.route = servers.trace(self.mail, [*trusted, name])
                    self.add(NOTE, f"{name} is the filter in front of your mail service",
                             f"The public settings of {mine} say so. So it was treated as a part of your own "
                             "mail service.")
                    return

    # --- the From line -----------------------------------------------------

    def sender(self):
        lines = self.mail.all("from")
        if len(lines) > 1:
            self.add(STRONG, "It has more than one sender line",
                     "An email may only have one From line. With two, the check can look at one "
                     "while your mail program shows you the other.",
                     "A badly written program could do this, but mail services rarely let it through.",
                     ["From: " + line for line in lines[:5]], identity=True)
        elif not re.fullmatch(r"[^\s@.]+(\.[^\s@.]+)*", self.domain) or "@" in self.address.local:
            self.domain = ""
            self.add(NOTE if self.bare else WEAK, "The sender line is missing or broken",
                     "Every email needs a From line with an address. Without one, nobody can be checked.",
                     "Some old devices, such as scanners and alarm systems, send broken lines.",
                     ["From: " + line for line in lines] or ["(no From line)"], identity=True)
        elif len(self.froms) > 1 or self.address.extra:
            everyone = [a.address for a in self.froms] + self.address.extra
            mixed = len({owner(a.rpartition("@")[2]) for a in everyone}) > 1
            self.add(STRONG if mixed else WEAK, "It names more than one sender",
                     "The From line holds several addresses. The checks may look at one, while your "
                     "mail program shows another.",
                     "It's allowed when several people write one email together, but almost nobody does.",
                     ["From: " + lines[0]], identity=True)
        if self.route.entry and self.domain and not domains.looks_like_a_domain(readable(self.domain)) \
                and self.domain.rpartition(".")[2] not in INSIDE_ONLY:
            self.add(WEAK, "The sender's address can't exist",
                     f"No address on the internet ends in {shown(self.domain).rpartition('.')[2]}. "
                     "Nobody could answer it.",
                     "Machines inside a company's own network may use such names.",
                     ["From: " + lines[0]], identity=True)
        hidden = _hidden_letters(" ".join(lines))
        if hidden:
            self.add(WEAK, "The sender line has invisible letters",
                     "It holds letters that you can't see. They are used to get past filters, or to "
                     "turn text around so that it reads as something else.",
                     "Copying a name from a web page can bring them along.",
                     ["From: " + lines[0]], identity=True)

    # --- SPF, DKIM and DMARC -------------------------------------------------

    def _list_names(self):
        """The names that the email gives for its mailing list. A sender can make them up."""
        return [name for header in ("list-id", "list-post", "list-unsubscribe") for name in
                re.findall(r"<(?:mailto:[^@>]*@)?([\w.-]+)[>?]", self.mail.first(header)[:2000])]

    def _find_helper(self, passed):
        """Did a mailing list or a forwarder handle it, and does a passed check prove that?"""
        places = self._list_names()
        path = self.mail.first("return-path")
        if re.match(r"<?(srs[01]|prvs)[=+-]", path, re.I) or self.mail.all("resent-from") \
                or self.mail.all("x-forwarded-to"):
            places += [a.domain for a in addresses(path)]
        for place in places:
            if not same_owner(place, self.domain) and any(same_owner(place, r.domain) for r in passed):
                return owner(place)
        return ""

    def results(self):
        results = self.route.results
        domain, name = self.domain, shown(self.domain)
        for line in self.route.lines:
            if line.believed:
                self.proof = ["Authentication-Results: " + line.text]
                break
        else:
            self.proof = []
        if not domain:
            return
        spf = next((r for r in results if r.method == "spf"), None)
        dkim = [r for r in results if r.method == "dkim"]
        dmarc = next((r for r in results if r.method == "dmarc"), None)
        passed = [r for r in dkim + ([spf] if spf else []) if r.result == "pass" and r.domain]
        fitting = [r for r in passed if same_owner(r.domain, domain) or _google_signed(r.domain, domain)]
        broken = [r for r in dkim + ([spf] if spf else []) if r.result in ("fail", "softfail")]
        self.helper = self._find_helper(passed)
        verdict = dmarc.result if dmarc else ""
        signers = [r.domain for r in dkim if r.result == "pass" and r.domain]
        accounts = [d for d in signers if d.endswith(".onmicrosoft.com")]
        stranger = accounts and not any(same_owner(d, domain) or _google_signed(d, domain) for d in signers) \
            and not any(_akin(d, domain) for d in accounts)

        if not results:
            self._no_results()
            entry = self.route.entry
            if entry and any(same_owner(domain, a.domain) for a in self._written_receivers()) \
                    and not _is_name_of(entry.sender, self.route.services):
                # Only a note: real emails showed far more colleagues here than fakes.
                self.add(NOTE, "It claims to come from your own company, but came from outside",
                         f"It shows {name}, your own name, but another server delivered it, and nothing "
                         "says that it was checked. Colleagues who send from home cause this too.",
                         proof=["Received: " + entry.text])
        elif verdict in ("pass", "bestguesspass") and dmarc.domain and not same_owner(dmarc.domain, domain):
            self.state = "other"
            self.add(WEAK, "The check was about somebody else",
                     f"Your mail service checked {shown(dmarc.domain)}, but this email shows "
                     f"{name} as the sender.",
                     "Some mailing lists change the sender line after the check.", self.proof, True)
        elif stranger and not self.accounts.extend(accounts) and (verdict in ("pass", "bestguesspass") or fitting and verdict != "fail"):
            # Seen in real phishing from April 2026, sent as a car maker and a newspaper.
            self.state = "other"
            self.add(WEAK, f"Another Microsoft customer may have sent it, not {name}",
                     f"The checks passed, but only because {name} allows all of Microsoft's shared servers, "
                     f"and every Microsoft customer uses those. The signature belongs to the account "
                     f"{accounts[0]}, which has a different name.",
                     f"Many honest companies have an account name that doesn't fit, for example after a "
                     "new company name.", self.proof, identity=True)
        elif verdict in ("pass", "bestguesspass") or (fitting and verdict != "fail"):
            self.state = "confirmed"
            text = (f"Your mail service checked it: the email came from a server that {name} allows, "
                    f"or carries its valid signature.")
            if verdict != "pass":
                text += f" {name} has published no rule for fakes (DMARC), so this proof is a bit weaker."
            self.add(GOOD, f"It really came from {name}", text, proof=self.proof)
            if owner(domain) in domains.FREE_NAMES or domain.endswith(tuple("." + n for n in domains.FREE_NAMES)):
                self.add(WEAK, "It comes from a free address for testing",
                         f"Anyone can get a name like {name} within minutes. Companies rarely write from one.",
                         "A very small company, or one that is just starting.",
                         ["From: " + self.mail.first("from")], identity=True)
            if is_free_mail(domain):
                self.add(NOTE, "The address is real, but the name may not be",
                         f"Anyone can open an account at {name} under any name. The check only proves "
                         "the address, not the person.")
            if spf and spf.result in ("fail", "softfail"):
                self.add(NOTE, "One of the checks failed, and that's normal here",
                         "The server that delivered it isn't on the sender's list (SPF). That happens "
                         "when an email is forwarded. The signature is still valid, and that is enough.")
        elif verdict == "fail":
            self.state = "failed"
            self._failed(name, dmarc.policy, broken)
        elif passed:
            self.state = "other"
            who = " and ".join(sorted({shown(owner(r.domain)) for r in passed})[:3])
            self.add(WEAK, f"It was sent by {who}, not by {name}",
                     f"The check proves that {who} sent it. Nothing proves that {name} allowed that.",
                     self._helper_text() or "Small companies often send newsletters or invoices through "
                     "another service without setting it up fully.", self.proof)
        elif broken:
            self.state = "failed"
            mine = self._is_mine(domain)
            self.add(STRONG if mine else WEAK, f"The checks for {name} failed",
                     "The server that sent it isn't on the sender's list, or its signature is broken. "
                     f"{name} has published no rule on what that means."
                     + (" It's your own company's name, which makes it a good name to copy." if mine else ""),
                     "Wrong settings at the sender, or an email that was forwarded to you.", self.proof)
        elif self.route.entry and self._is_mine(domain):
            self.state = "failed"
            self.add(STRONG, "It claims to come from your own company, but came from outside",
                     f"It shows {name}, your own name, but a stranger's server delivered it and there "
                     "was nothing to prove it.",
                     "A service that sends for your company and isn't set up.", self.proof, True)
        else:
            self.add(NOTE, f"{name} doesn't protect its name",
                     "Your mail service found nothing to check: no list of allowed servers, and no "
                     "signature. Anyone could have written this address.", proof=self.proof)

    def signatures(self):
        """Checks the signatures again, with the keys that the owners publish."""
        if not self.online or not self.raw:
            return
        if isinstance(self.raw, outlook.FromOutlook):
            self.add(NOTE, "Outlook changed the file",
                     "A .msg file doesn't keep the email exactly as it was sent, so its signature can't be checked "
                     "again. Save it as .eml if you can.")
            return
        found = signature.check(self.raw, self.online.txt)
        proof = [f"{s.domain}: {s.result}" for s in found]
        good = [s.domain for s in found if s.result == signature.GOOD]
        fitting = [d for d in good if same_owner(d, self.domain) or _google_signed(d, self.domain)]
        name = shown(self.domain)
        if fitting and self.domain and len(self.mail.all("from")) == 1:
            if self.state != "confirmed":
                self.state = "confirmed"
                self.drop("It really came from", "The check was about", "Another Microsoft customer", "It was sent by",
                          "The checks for", "It claims to come from your own", "It failed the check",
                          "Your mail service left no", "The lines that show the route", f"{name} doesn't protect")
                self.accounts = []
                if is_free_mail(self.domain):
                    self.add(NOTE, "The address is real, but the name may not be",
                             f"Anyone can open an account at {name} under any name.")
            self.signed = True
            self.add(GOOD, f"The signature of {name} is real",
                     f"This tool checked it itself, with the key that {shown(fitting[0])} publishes. So this email, "
                     "with its text, was signed there and not changed since.", proof=proof)
            return
        claimed = {r.domain for r in self.route.results if r.method == "dkim" and r.result == "pass"}
        mine = [s for s in found if same_owner(s.domain, self.domain) or s.domain in claimed]
        if any(s.result in (signature.CHANGED, signature.TEXT_ONLY) for s in mine) and claimed:
            self.add(NOTE, "The file isn't the same any more",
                     "Your mail service found a good signature, but it doesn't fit this file. Some services "
                     "change an email after the check, and saving a part of it does this too. If somebody "
                     "gave you the file, they could have changed it.", proof=proof)
        elif any(s.result == signature.NO_KEY for s in mine):
            self.add(NOTE, "Its signature can't be checked any more",
                     "The key isn't published any more. Many senders change their keys after some months.", proof=proof)
        elif any(s.result == signature.PART_ONLY for s in mine):
            self.add(NOTE, "The signature covers only a part of the text",
                     "Anyone could have added something at the end.", proof=proof)

    def microsoft_customer(self):
        """Asks Microsoft if the account and the shown name belong to one customer."""
        if not self.online or not self.accounts or self.state != "other":
            return
        real = self.online.microsoft_customer(owner(self.domain))
        theirs = self.online.microsoft_customer(self.accounts[0])
        if not real or not theirs:
            return
        name = shown(self.domain)
        self.drop("Another Microsoft customer")
        proof = [f"{self.domain}: customer {real}", f"{self.accounts[0]}: customer {theirs}"]
        if real == theirs:
            self.state = "confirmed"
            self.add(GOOD, f"It really came from {name}",
                     f"The signing account has another name, {self.accounts[0]}, but Microsoft says that both "
                     "belong to the same customer.", proof=proof)
        else:
            self.add(STRONG, f"Another Microsoft customer sent it, not {name}",
                     f"It was signed by {self.accounts[0]}. Microsoft says that this account and {name} belong to "
                     "two different customers.", "Two parts of one company can have separate accounts.", proof, True)

    def _helper_text(self):
        return (f"It came through {shown(self.helper)}, a mailing list or forwarding service. They "
                "often break these checks for honest reasons. But a scammer can run a list too."
                if self.helper else "")

    def _failed(self, name, policy, broken):
        text = (f"Nothing proves that {name} sent it: the server isn't on its list, or belongs to "
                "somebody else, and there is no valid signature from it.")
        if policy in ("quarantine", "reject"):
            wish = "refuse" if policy == "reject" else "put in the spam folder"
            text += f" {name} asks everyone to {wish} emails like this one."
        mine = self._is_important(self.domain)
        if self.helper:
            strength = WEAK
        elif policy in ("quarantine", "reject"):
            strength = STRONG
        elif mine:
            strength = STRONG
            text += f" And {name} is {mine}, which makes it a good name to copy."
        else:
            strength = WEAK
        gate = servers.filter_in_front(self.route)
        if gate and strength == STRONG:
            strength = WEAK
            text += f" But it came through {gate}, a filter. If that is your company's filter, it can cause this."
        self.add(strength, f"It failed the check for {name}", text,
                 (f"Your company's own filter. Then try again with --trust {gate}." if gate else "") or
                 self._helper_text() or "An email that was forwarded to you and changed on the way, or "
                 "a service that sends for the owner and isn't set up correctly.", self.proof)

    def _no_results(self):
        claims = [line for line in self.route.lines if line.results]
        copied = [line for line in claims if servers.owner(line.server) in self.route.services]
        if self.route.at_the_end:
            self.add(NOTE, "The check results can't be believed",
                     f"They stand at the very end, in the name of {copied[0].server}. Some mail services "
                     "write them there, but a sender can do that too.",
                     proof=["Authentication-Results: " + copied[0].text])
        elif copied and self.route.hops:
            self.add(WEAK, "Somebody wrote results in the name of your mail service",
                     f"A line says that {show(copied[0].server)} checked this email, but it stands in "
                     "the part that the sender could write. So it isn't believed.",
                     "The email may have passed through the same service before.",
                     ["Authentication-Results: " + copied[0].text], identity=True)
        elif not self.route.hops:
            self.add(NOTE, "The lines that show the route are missing",
                     "Without the \"Received\" lines it isn't clear who wrote the rest. Copy all "
                     "headers, or name your mail service with --trust.")
        else:
            self.add(NOTE, "Your mail service left no check results",
                     "Nothing in the believable part says whether the sender was checked."
                     + (" There are results further down, but the sender could have written them."
                        if claims else ""))

    # --- names that look alike -----------------------------------------------

    def _written_receivers(self):
        """The addresses that a server wrote down as the receiver."""
        written = [a for h in ("delivered-to", "x-original-to") for v in self.mail.all(h)[:3] for a in addresses(v)]
        entry = re.search(r"\bfor\s+<([^<>\s]+@[^<>\s]+)>", self.route.entry.text) if self.route.entry else None
        return written + (addresses(entry[1]) if entry else [])

    def _receivers(self):
        """The receiver's own domains. To is only used if no server wrote down the receiver.

        Bulk emails often have the sender's own address in To, and that says nothing."""
        written = self._written_receivers()
        mine = self.address.address.lower() if self.address else ""
        to = [a for v in self.mail.all("to")[:3] for a in addresses(v)[:10] if a.address.lower() != mine]
        for found in written, to:
            found = [a.domain for a in found if a.domain and not is_free_mail(a.domain)]
            if found:
                return found
        return []

    def _is_mine(self, domain):
        return any(same_owner(domain, mine) for mine in self._receivers())

    def _important(self):
        """Names worth copying, and why: the user's own list, the receiver, well-known names."""
        for name in self.known:
            yield name, "a name on your list"
        for name in self._receivers():
            yield name, "the receiver's own company"
        for name in sorted(self.people.domains)[:3000]:
            yield name, "in your contacts"
        for name in domains.known_names():
            yield name, "a well-known name"

    def _is_important(self, domain):
        return next((why for name, why in self._important() if same_owner(name, domain)), "")

    def lookalikes(self):
        if not self.domain or is_free_mail(self.domain):
            return
        proof = ["From: " + self.mail.first("from")]
        mixed = domains.mixed_alphabets(self.domain)
        if not self._is_important(self.domain.removesuffix(".invalid")):
            for name, why in self._important():
                # Some mailing lists add .invalid to a real address, so that nobody answers it.
                hit = lookalike(self.domain.removesuffix(".invalid"), name)
                if hit:
                    strong, reason = hit
                    self.add(STRONG if strong else WEAK,
                             f"{shown(self.domain)} looks like {shown(name)}",
                             f"They are two different names: {reason}. {shown(name)} is {why}.",
                             "Two companies can have similar names, and some companies own both.",
                             proof, identity=True)
                    return
            hit = domains.company_index().find(self.domain)
            if hit:
                self.add(WEAK, f"{shown(self.domain)} looks like {shown(hit[0])}",
                         f"They are two different names: {hit[1]}. {shown(hit[0])} is a large company.",
                         "Two companies can have similar names, and some companies own both.", proof, identity=True)
                return
        if mixed:
            self.add(STRONG, "The sender's address mixes two alphabets",
                     f"In \"{mixed}\", some letters come from another alphabet and only look like ours.",
                     "There is hardly an honest reason for this.", proof, identity=True)

    # --- the name that the mail program shows ---------------------------------

    def shown_name(self):
        if not self.address or not self.domain:
            return
        visible = " ".join(unicodedata.normalize("NFKC", self.address.name).split())[:300]
        proof = ["From: " + self.mail.first("from")]
        clean = "".join(c for c in visible if unicodedata.category(c) != "Cf"
                        and not "\U000e0100" <= c <= "\U000e01ef")

        fancy = [c for c in self.address.name if unicodedata.name(c, "").startswith(
            ("LATIN LETTER SMALL CAPITAL", "MATHEMATICAL ")) and c.isalpha()]
        if len(fancy) > 2:
            self.add(WEAK, "The name is written with special letters",
                     "They look like normal letters in another style, but a filter that searches for a word "
                     "doesn't find it.",
                     "Some people do this for looks.", proof, identity=True)
        for inside in re.findall(r"[^\s<>\"'(),:;\[\]@]+@([\w.-]+\.\w+)", clean):
            if not same_owner(inside, self.domain):
                rewritten = inside.lower() in self.address.local.lower()
                through_list = rewritten and self.state == "confirmed"
                # An invoice service shows its customer like this, and answers go to the customer.
                reply = next(iter(addresses(self.mail.first("reply-to"))), None)
                service = self.state != "failed" and reply and same_owner(reply.domain, inside) \
                    and not self._is_important(inside)
                self.add(WEAK if through_list or service else STRONG, "The name shows another address",
                         f"The name says {show(inside)}, but the real address is at {shown(self.domain)}. "
                         "Many phones only show the name.",
                         "Some mailing lists write the first sender's address into the name."
                         if through_list else "Services that send invoices for others do this.",
                         proof, identity=True)
                return
        for word in re.findall(r"(?<![\w@.-])[\w-]+(?:\.[\w-]+)+", clean):
            if domains.looks_like_a_domain(word) and not same_owner(word, self.domain):
                if owner(word.lower()).split(".")[0] == owner(self.domain).split(".")[0]:
                    continue  # Northbank.example at northbank.sg
                if len(word.split(".")[0]) == 1 or word.split(".")[0].lower() in TITLES:
                    continue  # R.Hughes or Mr.George, and .hughes and .george could be endings
                if self._is_mine(word):
                    self.add(STRONG, "The name uses your own company's address",
                             f"The name says {show(word)}, which is yours, but the real address is at "
                             f"{shown(self.domain)}.",
                             "A tool that your company uses may do this.", proof, identity=True)
                    return
                self.add(WEAK, "The name shows another website",
                         f"The name says {show(word)}, but the real address is at {shown(self.domain)}.",
                         "A service that sends for that company may do this.", proof, identity=True)
                return
        for word in re.findall(r"[^\W_]+", clean):
            if not word.isascii() and re.search("[A-Za-z]", word) and foreign_letters(word):
                sure = domains.shape(word).isascii()
                self.add(STRONG if sure else WEAK, "The name mixes two alphabets",
                         f"In \"{word}\", some letters come from another alphabet and "
                         f"{'only' if sure else 'may only'} look like ours. That gets a copied name past the filters.",
                         "There is hardly an honest reason for this." if sure else
                         "A few brands and short words mix alphabets on purpose.", proof, identity=True)
                return
        words = re.findall(r"[^\W_]+", re.sub(r"\bvia \w+", " ", clean, flags=re.I))  # Jo (via GitHub)
        if re.search(r"\bbot\b", clean, re.I):  # a program that a project named after GitHub
            words = [w for w in words if w.lower() not in ("github", "gitlab")]
        words += [a + b for a, b in zip(words, words[1:])] + \
                 [a + b + c for a, b, c in zip(words, words[1:], words[2:])]  # Bank of America
        words += [re.sub(r"[./]", "", w) for w in re.findall(r"\b(?:[A-Z][./]){2,}[A-Z]?", clean)]  # D.H.L
        inside = owner(self.domain) in self.route.services  # a tool in your own company, such as "GitHub Bot"
        for name, why in () if inside else self._important():
            label = readable(owner(name)).split(".")[0]
            alone = label in WHOLE_NAME and clean.strip().lower() in (label, name) \
                and label not in self.address.address.lower()
            if len(label) < 3 or label in EVERYDAY and not alone or domains.same_company(name, self.domain) \
                    or readable(owner(self.domain)).split(".")[0] == label:
                continue
            for word in words:
                if word.lower() == label and (len(label) > 4 or word.isupper()):
                    self.add(WEAK, f"It calls itself {show(word)}, but doesn't write from there",
                             f"{shown(name)} is {why}. This address is at {shown(self.domain)}.",
                             "It can be a person or a shop with the same name, or a service that sends for them.",
                             proof, identity=True)
                    return
                if len(label) > 4 and (foreign_letters(word) or why == "a well-known name") \
                        and word.lower() != label and domains.shape(word) == domains.shape(label):
                    self.add(STRONG, f"The name only looks like {label}",
                             "Some letters in it were swapped for others that look the same.",
                             "There is hardly an honest reason for this.", proof, identity=True)
                    return

        else:
            if not inside:
                self._company_name(clean, proof)

        letters = re.sub(r"[\W_]", "", readable(self.address.address)).lower()
        if self.state == "confirmed" and words and not is_free_mail(self.domain) and not any(
                len(w) > 2 and w.lower() in letters for w in words):
            self.add(NOTE, "The name and the address have nothing in common",
                     f"The name says {show(visible, 80)}, and the address is {show(self.address.address)}. "
                     "Only the address was checked. Anyone can type any name.", proof=proof)

    def _company_name(self, clean, proof):
        """The long list of companies. Many are everyday words, so nothing else may stand in the name."""
        words = re.findall(r"[^\W_]+", re.sub(r"['’`]", "", domains.without_accents(clean)).lower())
        while words and words[-1] in domains.AROUND:
            words.pop()
        while words and words[0] in domains.AROUND:
            words.pop(0)
        site = domains.companies().get("".join(words))
        address = re.sub(r"[\W_]", "", readable(self.address.address)).lower()
        if not site or "".join(words) in address or owner(site).split(".")[0] in address \
                or domains.same_company(site, self.domain):
            return
        self.add(WEAK, f"It calls itself {show(clean, 60)}, but doesn't write from there",
                 f"The company with this name is at {shown(site)}. This address is at {shown(self.domain)}.",
                 "It can be another company or a person with the same name, or a service that sends for them.",
                 proof, identity=True)

    # --- the people you deal with ------------------------------------------------

    def contacts(self):
        a = self.address
        if not self.people.names or not a or not self.domain:
            return
        address, proof = a.address.lower(), ["From: " + self.mail.first("from")]
        if address in self.people.names:
            self.add(NOTE, "You know this address",
                     "It's in the contacts that you gave. That doesn't show who used it today: an account can be stolen.")
            return
        for real in self.people.names:
            reason = folk.mailbox_lookalike(address, real)
            if reason:
                self.add(STRONG if "swaps" in reason else WEAK, f"The address looks like {show(real)} from your contacts",
                         f"They are two different addresses: {reason}.",
                         "One person can have two similar addresses.", [*proof, "Your contact: " + real], identity=True)
                return
        usual = self.people.called(a.name)
        if usual:
            self.add(WEAK, f"{show(a.name, 60)} writes from another address than usual",
                     f"In your contacts, this name has {show(', '.join(usual[:3]))}. This email came from {show(address)}. "
                     "Anyone can type any name.",
                     "People have private addresses, and two people can have one name.", proof, identity=True)

    def pairs(self):
        """Two names in one email that look alike. In a copied conversation, the real one often
        still stands in the old messages below, or somebody invented is in copy."""
        def also(header):
            return [p.address.lower() for v in self.mail.all(header)[:3] for p in addresses(v) if p.domain]
        senders = ([self.address.address.lower()] if self.address and self.domain else []) + also("reply-to")
        others = also("to") + also("cc")
        quoted = folk.in_text(self.body.text[:200000]) if self.body else []
        for one in dict.fromkeys(senders + others):
            for two in dict.fromkeys(senders + others + quoted):
                a, b = one.rpartition("@")[2], two.rpartition("@")[2]
                if one == two or not domains.looks_like_a_domain(b) or domains.same_company(a, b) and a != b:
                    continue
                if a == b:
                    swapped = "swaps" in folk.mailbox_lookalike(one, two) and one in senders
                    reason = "one swaps letters for others that look the same" if swapped else ""
                else:
                    hit = lookalike(a, b)
                    reason = hit[1] if hit and (hit[0] or one in senders and "one letter" in hit[1]) else ""
                    swapped = hit and hit[0]
                if reason:
                    seen = any(f.title.startswith((f"{shown(a)} looks like", "Your answer goes to a look-alike"))
                               for f in self.findings)
                    if not seen:
                        self.add(STRONG if swapped else WEAK, "Two addresses in this email look alike",
                                 f"{show(one)} and {show(two)} are not the same: {reason}. In a copied conversation, one is "
                                 "real and the other belongs to a scammer.",
                                 "Two companies can have similar names, and people make typing mistakes.",
                                 [one, two], identity=True)
                    return

    def wants(self):
        """A request for money makes everything else more important, even from a real address."""
        found = asks.asked(f"{decode_words(self.mail.first('subject'))}. {self.body.text}") if self.body else None
        if not found:
            return
        kind, words = found
        bulk = bool(self._list_names())
        if kind == "bank":
            self.wants_money = True
            self.add(WEAK, "It says that a bank account has changed",
                     "This is how companies lose the most money to emails. It can even come from the supplier's real "
                     "address, after somebody broke into their mailbox.",
                     "Companies do change their bank sometimes. Then a call confirms it.", [words])
            self.todo.append("Don't pay yet, and don't ask by answering this email: the scammer may be reading there. Call "
                             "them on a number from an old invoice or contract, not on one from this email.")
        elif kind == "gift" and not bulk:
            self.wants_money = True
            self.add(WEAK, "It wants you to buy gift cards",
                     "Whoever gets the code has the money, and nobody can bring it back. Scammers play the boss for this.",
                     "Some offices give gift cards as presents.", [words])
            self.todo.append("Don't buy anything yet. Call the person, or ask them face to face.")
        elif kind == "there" and not bulk and is_free_mail(self.domain) and not self.body.links \
                and self.address.address.lower() not in self.people.names:
            self.add(NOTE, "It only asks if you have time",
                     "It comes from a free mailbox and doesn't say what it is about. Scammers who play the boss begin like "
                     "this, and ask for gift cards or a payment next.", proof=[words])

    # --- the subject, and what the filters thought ------------------------------

    def subject(self):
        subject = decode_words(self.mail.first("subject"))
        if _hidden_letters(subject):
            self.add(WEAK, "The subject has invisible letters",
                     "They stand between the normal letters, so that a filter that looks for a word doesn't find it.",
                     "Copying text from a web page can bring one along.", ["Subject: " + subject])
        hit = re.match(r"[^\w\[]*[\w.+-]+@([\w-]+(?:\.[\w-]+)+)", subject)
        if hit and self.domain and domains.looks_like_a_domain(hit[1]) \
                and not same_owner(hit[1], self.domain) and not self._is_mine(hit[1]):
            self.add(WEAK, "The subject starts with another address",
                     f"It begins with {show(hit[0])}, but the real address is at {shown(self.domain)}. "
                     "On a phone, that can look like the sender.",
                     "Programs that report on an account may write its address there.",
                     ["Subject: " + subject], identity=True)

    def filters(self):
        """What a spam filter wrote. A sender could write this too, but would only harm himself."""
        mail = self.mail
        found = ""
        for header, pattern in SPAM_LINES:
            for value in mail.all(header):
                if not found and re.search(pattern, value, re.I):
                    found = f"{header}: {value}"
        if found:
            phishing = re.search(r"CAT:(H?PHI?SH|SPOOF|[DUBG]IMP)\b", found)
            self.add(WEAK, "A filter on the way marked it as " + ("phishing" if phishing else "spam"),
                     "A mail service had already looked at this email and didn't trust it. Filters also "
                     "look at the text and the links, which this tool can't see.",
                     "Filters are wrong sometimes, mostly with newsletters.", [found])

    # --- where answers go ----------------------------------------------------

    def reply_to(self):
        mail, name = self.mail, shown(self.domain)
        path = next((a for a in addresses(mail.first("return-path")) if a.domain), None)
        if path and self.domain and not same_owner(path.domain, self.domain):
            self.add(NOTE, "Failed deliveries go to another company",
                     f"If it can't be delivered, {shown(path.domain)} hears about it, not {name}. That "
                     "is normal for newsletters and online shops.",
                     proof=["Return-Path: " + mail.first("return-path")])
        reply = next((a for a in addresses(mail.first("reply-to")) if a.domain), None)
        if not reply or not self.domain:
            return
        proof = ["From: " + mail.first("from"), "Reply-To: " + mail.first("reply-to")]
        there = shown(reply.domain)
        same = same_owner(reply.domain, self.domain)
        if is_free_mail(self.domain) and is_free_mail(reply.domain):
            if reply.address.lower() != self.address.address.lower():
                self.add(WEAK, "Your answer goes to another mailbox",
                         f"It came from {show(self.address.address)}, but an answer goes to "
                         f"{show(reply.address)}. Scammers do this when the first account will be closed.",
                         "Some people use one mailbox to send and another to read.", proof, identity=True)
            return
        if same:
            return
        sent_to = {a.address.lower() for h in ("to", "cc") for v in self.mail.all(h)[:3] for a in addresses(v)}
        to_list = reply.address.lower() in sent_to or any(
            same_owner(place, reply.domain) for place in self._list_names())
        hit = lookalike(reply.domain, self.domain)
        if hit:
            self.add(STRONG, "Your answer goes to a look-alike address",
                     f"The sender shows {name}, but an answer goes to {there}: {hit[1]}.",
                     "A company can own both names.", proof, identity=True)
        elif to_list and self.state != "failed" or \
                self.helper and same_owner(reply.domain, self.helper):
            self.add(NOTE, "Your answer goes to the mailing list",
                     "That is normal for a list. Everyone on it may read your answer.", proof=proof)
        elif is_free_mail(reply.domain):
            self.add(WEAK, "Your answer goes to a free mailbox",
                     f"The sender shows {name}, but an answer goes to {there}, where anyone can open "
                     "an account.",
                     "Contact forms on websites do this, so that you can answer the visitor.",
                     proof, identity=True)
        elif self.state == "confirmed":
            self.add(NOTE, "Your answer goes to another company",
                     f"An answer goes to {there}. Help desks and newsletters often work like this.",
                     proof=proof)
        else:
            self.add(WEAK, "Your answer goes to another company",
                     f"The sender shows {name}, but an answer goes to {there}.",
                     "Help desks and newsletters often work like this.", proof, identity=True)

    # --- the way through the servers -------------------------------------------

    def route_clues(self):
        route = self.route
        entry = route.entry
        shared = route.services & {"google.com", "outlook.com"}  # strangers use their servers too
        if entry and not shared and _is_name_of(entry.sender, route.services) and not (
                entry.checked and servers.owner(entry.checked) in route.services):
            self.add(NOTE, "The sending server used your mail service's name",
                     f"It introduced itself as {show(entry.sender)}, but nothing confirms that. Usually it's "
                     "a second server of the same company.", proof=["Received: " + entry.text])
        elsewhere = [line for line in route.lines if not line.believed and line.results]
        if route.results and elsewhere:
            says = {r.result for line in elsewhere for r in line.results}
            self.add(NOTE, "It holds other check results, and they were ignored",
                     f"Further down, a line says {'that every check passed' if says == {'pass'} else 'something else'}. "
                     "Your mail service didn't write it. Another server may have, or the sender.",
                     proof=["Authentication-Results: " + elsewhere[0].text])

        # Times never change the answer. Too many honest clocks are wrong.
        timed = [h for h in route.hops if h.time]
        for newer, older in zip(timed, timed[1:]):
            gap = newer.time - older.time
            if gap < timedelta(days=-1):
                self.add(NOTE, "The route goes back in time",
                         f"One server got it {_length(-gap)} before the server that sent it on. That can be "
                         "a made-up line, or a server with a wrong clock.",
                         proof=["Received: " + newer.text, "Received: " + older.text])
                break
            if gap > timedelta(hours=6):
                self.add(NOTE, f"It waited {_length(gap)} on the way",
                         "Usually an email takes seconds. A long wait can come from a busy or broken server, "
                         "or from a service that makes unknown senders try again.",
                         proof=["Received: " + newer.text, "Received: " + older.text])
                break
        arrival = (entry or (route.hops[0] if route.hops else None))
        written = _date(self.mail.first("date"))
        if written and arrival and arrival.time and written - arrival.time > timedelta(days=1):
            self.add(NOTE, "It's dated in the future",
                     f"Its date is {_length(written - arrival.time)} after it arrived. Some senders do this "
                     "to stay on top of the inbox, but it can also be a computer with a wrong clock.",
                     proof=["Date: " + self.mail.first("date")])
        if self.mail.broken_lines or self.mail.cut:
            self.add(NOTE, "Some lines could not be read",
                     "The email is longer than this tool reads, or has lines that break the rules, so "
                     "something may be missing here.")

    # --- the text, the links and the files ---------------------------------------

    def text(self):
        body = self.body
        if not body:
            return
        code = next((link for link in body.links if link.place.startswith("in a QR code")), None)
        if code and not same_owner(code.host, self.domain):
            self.add(WEAK, "A link hides in a QR code",
                     f"The code {code.place[13:]} opens {shown(code.host)}. Scammers use such codes, because many filters "
                     "don't read them, and a phone has less protection than a computer at work.",
                     "Tickets, events and apps use QR codes too.", [f"{code.host}, {code.place}"])
        for link in body.links:
            if link.fake_front:
                front = "." in link.fake_front
                self.add(STRONG if front else WEAK, "A link hides where it goes",
                         f"It starts with \"{link.fake_front}\", but everything before the @ is ignored. It really "
                         f"opens {shown(link.host)}.", "There is hardly an honest reason for this.",
                         [f"https://{link.fake_front}@{link.host}"])
                break
        for link in body.links:
            if servers.is_outside(link.host):
                self.add(WEAK, "A link goes to a bare number",
                         f"It opens {link.host}. Companies use a name that you can read.",
                         "A few small programs and test servers have no name.", [link.where()])
                break
        self._copied_links()
        for host in dict.fromkeys(link.host for link in body.links):
            pieces = host.split(".")
            place = next((p for p in (".".join(pieces[i:]) for i in range(1, min(len(pieces), 12)))
                          if p in domains.shared_endings() and p not in CODE_PLACES), "")
            if place and not same_owner(host, self.domain):
                self.add(WEAK, "A link goes to a place where anyone can open a page",
                         f"It opens {shown(host)}. Anyone can get a page under {place} within minutes, without "
                         "showing who they are.", "Small projects and programmers use such places too.", [next(link for link in body.links if link.host == host).where()])
                break
        inside = body.found.names if body.found else []
        for name in body.files + inside:
            clean = "".join(c for c in name if unicodedata.category(c) != "Cf").strip(" .")
            if re.search(rf"\.({PROGRAM})$", clean, re.I):
                self.add(STRONG, "A file in it is a program",
                         f"\"{name}\" would run on your computer. Almost no honest sender mails programs.",
                         "Programmers sometimes send each other scripts.", [name])
                break
            if clean.lower().endswith((".mobileconfig", ".mobileprovision")):
                self.add(WEAK, "A file in it changes the settings of a phone",
                         f"\"{name}\" is a profile for iPhones and Macs. Whoever made it can send your internet "
                         "traffic through their own server.",
                         "Companies and schools use profiles for their own devices.", [name])
                break
            if clean.endswith("(with a small program inside)") or re.search(rf"\.({PAGE_OR_DISK})$", clean, re.I):
                self.add(WEAK, "A file in it can hide something",
                         f"\"{name}\" is a web page, a disk or a file with a program inside. Scammers use them, "
                         "because many filters don't look into them.",
                         "Some banks and printers send web pages as files.", [name])
                break
        for name, address in body.found.outside[:1] if body.found else ():
            link = texts.open_up(address)
            self.add(WEAK, "A document loads something from the internet",
                     f"\"{name}\" fetches a part from {shown(link.host) if link else 'a server'} as soon as you open it. That part can be a program.",
                     "Some companies keep their letterhead on a server.", [address[:300]])
        if body.found and body.found.payments:
            payee = show(body.found.payments[0], 60)
            self.add(NOTE, f"A QR code in it pays {payee}",
                     "Anyone can make such a code. Before you pay, check that your bank shows the name of the company "
                     "that you owe money to.")
        if body.found and body.found.locked:
            self.add(NOTE, "A file in it is locked",
                     f"\"{body.found.locked[0]}\" needs a password, so neither this tool nor a virus scanner can look "
                     "inside. Banks do this, and so do scammers, who write the password in the email.")
        noise = re.search(r"(?<![\w/=+.&?%-])(?=[A-Za-z]*\d)(?=\w*[a-z])(?=\w*[A-Z])[A-Za-z0-9]{60,}(?![\w/=+.&?%-])",
                          body.text[:3000])
        if noise and not self._list_names():
            self.add(WEAK, "The text begins with random letters",
                     "Nobody can read them. They make every copy a bit different, so that filters don't see that "
                     "thousands of people got the same email.",
                     "Programmers send keys and codes that look like this.", [noise[0][:80]])
        if len(re.findall("[A-Za-z][\u00ad\u034f\u180e\u200b-\u200d\u2060-\u2064\ufeff]+[A-Za-z]", body.text[:100000])) > 4:
            self.add(NOTE, "The text has invisible letters inside words",
                     "You can't see them, but a filter that looks for a word doesn't find it. Scammers do this, and "
                     "so do some newsletters.")
        if body.inside:
            self.add(NOTE, "Another email is attached",
                     "If somebody sent it to you to look at, check that one with --inside. This report is about the "
                     "person who sent it on.")
        elif re.search(r"(?:-{3,} ?(?:Forwarded message|Original Message|Weitergeleitete Nachricht|Doorgestuurd bericht) ?-{3,}"
                       r"|Begin forwarded message:)", body.text[:5000], re.I):
            self.add(NOTE, "It was forwarded",
                     "This report is about the person who sent it on, not about the first sender. Ask for the first "
                     "email as an attachment, then use --inside.")

    def _copied_links(self):
        """Links that show one place and open another, or that open a look-alike."""
        known = list(self._important())
        for link in self.body.links:
            if same_owner(link.host, self.domain) or any(domains.same_company(link.host, n) for n, _ in known):
                continue
            seen = re.fullmatch(r"(?:https?://)?([\w-]+(?:\.[\w-]+)+)(?:[/?:].*)?", link.label.strip(), re.I)
            for name, why in known:
                if seen and same_owner(seen[1], name) and owner(name) not in FOLLOW_US and not domains.same_company(name, self.domain):
                    self.add(WEAK, f"A link shows {shown(name)}, but goes somewhere else",
                             f"You read {show(seen[1])}, but it opens {shown(link.host)}.",
                             "Newsletters count clicks this way, through another company.",
                             [f"{link.label} -> {link.host}"], identity=True)
                    return
                hit = lookalike(link.host, name)
                if hit and (hit[0] or "same name" not in hit[1]):
                    self.add(STRONG if hit[0] else WEAK, f"A link goes to a look-alike of {shown(name)}",
                             f"It opens {shown(link.host)}: {hit[1]}.", "Some companies own both names.",
                             [link.where()], identity=True)
                    return
        index = domains.company_index()
        for link in self.body.links:
            hit = not same_owner(link.host, self.domain) and index.find(link.host, words=False)
            if hit:
                self.add(WEAK, f"A link goes to a look-alike of {shown(hit[0])}", f"It opens {shown(link.host)}: {hit[1]}.",
                         "Two companies can have similar names, and some companies own both.", [link.where()], identity=True)
                return

    def ages(self):
        """Asks when the names were registered. Fresh scams nearly always use fresh names."""
        if not self.online:
            return
        entry = self.route.entry
        sent = entry.time if entry and entry.time else _date(self.mail.first("date"))
        if not sent:
            return
        ours = [self.domain] if self.domain and not is_free_mail(self.domain) else []
        links = [link.host for link in self.body.links] if self.body else []
        names = list(dict.fromkeys(owner(d) for d in ours + links))[:8]
        young = gone = None
        for name in names:
            if self._is_important(name) or not domains.looks_like_a_domain(name):
                continue
            day = self.online.registered(name)
            who = "The sender's name" if ours and same_owner(name, self.domain) else "The name in a link"
            if day == "gone":
                gone = gone or (who, name)
            elif day and timedelta(days=-3) < sent - day < timedelta(days=NEW_NAME):
                young = young or (who, name, day, sent - day)
        if young:
            who, name, day, gap = young
            self.add(WEAK, f"{who} was new",
                     f"{shown(name)} was registered on {day.day} {day:%b %Y}, {_length(max(gap, timedelta(hours=1)))} "
                     "before this email. Scammers use a name for some days and then take the next one.",
                     "Every honest company was new once.", [f"{name}: registered {day:%Y-%m-%d}"], identity=True)
        elif gone:
            self.add(WEAK, f"{gone[0]} doesn't exist any more",
                     f"Nobody owns {shown(gone[1])} today. Scam names are often switched off after some weeks.",
                     "If the email is old, the company may have closed.", [f"{gone[1]}: not registered"], identity=True)

    # --- an earlier email from the same sender --------------------------------------

    def compare(self, before):
        """A stolen account passes every check, but it often writes from another place."""
        old = _Case(before, servers.trace(before, self.route.services), self.known)
        if not old.address or not self.address or old.address.address.lower() != self.address.address.lower():
            self.add(NOTE, "The earlier email has another sender",
                     f"It came from {show(old.address.address) if old.address else 'nobody'}, so the two can't be compared.")
            return
        changes = [f"{what}: {was or 'none'} -> {now or 'none'}" for (what, was), (_, now)
                   in zip(old.habits(), self.habits()) if was != now and (was and now or what == "Answers go to")
                   and not (what == "Clock" and abs(_hours(was) - _hours(now)) <= 1)]  # summer time
        if len(changes) > 1:
            self.add(WEAK, "It was written in another way than the earlier email",
                     f"{len(changes)} habits of this sender are different. If someone stole the account, it looks like this.",
                     "A new computer, a phone or a journey changes these too.", changes, identity=True)
        else:
            self.add(NOTE, "It fits the earlier email",
                     "The way, the clock and the program are the same, or only one is different. That makes a stolen "
                     "account less likely, but doesn't rule it out.", proof=changes)

    def habits(self):
        mail, entry = self.mail, self.route.entry
        zone = re.search(r"[+-]\d{4}\b", mail.first("date"))
        program = mail.first("x-mailer") or mail.first("user-agent")
        reply = next(iter(addresses(mail.first("reply-to"))), None)
        number = mail.first("message-id").strip("<> ")
        return [("Clock", zone[0] if zone else ""),
                ("Program", " ".join(re.findall(r"[A-Za-z]{3,}", program)[:3])),
                ("Sent through", servers.owner(entry.checked or entry.sender) if entry else ""),
                ("Answers go to", reply.address.lower() if reply else ""),
                ("Kind of number", re.sub(r"[0-9a-f]{6,}|\d+|[A-Za-z0-9+/=_-]{12,}", "#", number.rpartition("@")[0])[:20]
                 + "@" + owner(number.rpartition("@")[2].lower()))]

    # --- the answer ----------------------------------------------------------

    def report(self):
        if self.online and self.online.silent:
            self.add(NOTE, "Not every question was answered",
                     "One of the public services gave no answer, so something may be missing here. Try again later.")
        strong = [f for f in self.findings if f.strength == STRONG]
        weak = [f for f in self.findings if f.strength == WEAK]
        doubt = any(f.identity for f in weak)
        # What a filter thought is about the same things, so it doesn't count as another sign.
        own = [f for f in weak if not f.title.startswith("A filter on the way")]
        in_text = [f for f in own if any(f is t for t in self.in_text)]
        # One about the sender and one in the text. In the test, no honest email had both.
        mixed = 0 < len(in_text) < len(own) or len(own) > 2
        together = mixed or doubt and (self.state == "failed" and not self.helper or self.wants_money)
        if strong or together:
            answer = "fake"
            if len(strong) > 1:
                sure, why = "Very sure", "Several strong signs point the same way."
            elif strong:
                sure, why = "Fairly sure", "One strong sign. Read its honest reason before you decide."
            else:
                sure, why = "Fairly sure", "It wants money, and the sender doesn't fit." if self.wants_money else \
                    "No sign is strong alone, but together they fit a fake sender."
        elif weak:
            answer = "careful"
            sure, why = "Not sure", "Something doesn't fit, but it often has an honest reason."
        elif self.state == "confirmed":
            answer = "clear"
            dmarc = any(r.method == "dmarc" and r.result == "pass" for r in self.route.results)
            if self.signed:
                sure, why = "Very sure", "This is about the address only. The signature was checked again, and it fits."
            elif self.route.sure == "high" and dmarc:
                sure, why = "Very sure", "This is about the address only. " + self.route.why
            else:
                sure, why = "Fairly sure", self.route.why if dmarc else (
                    "The address was checked, but its owner has published no rule for fakes.")
        else:
            answer = "unknown"
            sure, why = "Not sure", "Nothing proves who sent it."
        order = [STRONG, WEAK, GOOD, NOTE]
        self.findings.sort(key=lambda f: order.index(f.strength))
        a = self.address
        return Report(answer, sure, why, self.findings, self.route,
                      show(a.address) if a else "", show(a.name) if a else "",
                      show(decode_words(self.mail.first("subject"))), show(self.mail.first("date"), 60),
                      LIMITS if self.body else LIMITS[:-1] + [NO_TEXT],
                      list(self.online.names) if self.online else None, self.todo + TODO[answer])


def _google_signed(signer, domain):
    """Google signs with a name like northbank-example.20260707.gappssmtp.com for its
    customers who have no signature of their own."""
    return bool(re.fullmatch(re.escape(owner(domain).replace(".", "-")) + r"\.\d+\.gappssmtp\.com", signer))


def _akin(account, domain):
    """Does northbank.onmicrosoft.com or northbankgmbh.onmicrosoft.com fit northbank.example?"""
    a = re.sub("[^a-z0-9]", "", account.removesuffix(".onmicrosoft.com").rpartition(".")[2])
    b = re.sub("[^a-z0-9]", "", owner(domain).split(".")[0])
    size = min(4, len(b))
    return any(b[i:i + size] in a for i in range(len(b) - size + 1))


def _hidden_letters(text):
    """Finds invisible letters, but allows the ones that Arabic, Hindi or emoji need."""
    if re.search("[\u202a-\u202e\u2066-\u2069]", text):
        return True
    text = decode_words(text)
    if re.search("[\u202d\u202e]", text):
        return True
    return bool(re.search("[!-~][\U000e0100-\U000e01ef\u00ad\u034f\u180e\u200b-\u200f\u2060-\u2064\ufeff]+[!-~]", text))


def _is_name_of(name, services):
    return "." in name and servers.owner(name) in services


def _date(text):
    try:
        when = parsedate_to_datetime(text[:100])
        return when if when.tzinfo else when.replace(tzinfo=timezone.utc)
    except (ValueError, TypeError, IndexError, OverflowError, AttributeError):
        return None


def _hours(zone):
    return int(zone[:3]) + int(zone[0] + zone[3:]) / 60


def _count(number, word):
    return f"{number} {word}{'' if number == 1 else 's'}"


def _length(gap):
    hours = gap.total_seconds() / 3600
    if hours >= 48:
        return _count(round(hours / 24), "day")
    return _count(max(1, round(hours)), "hour")
