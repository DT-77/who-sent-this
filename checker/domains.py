"""Compares domain names: who owns them, and do they look alike?"""

import datetime
import functools
import re
import unicodedata
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"

# Letters from other alphabets that look like ours. Short on purpose: the ones
# that real tricks use. The full list is Unicode's confusables.txt.
TWINS = str.maketrans({
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x", "і": "i",
    "ј": "j", "ѕ": "s", "ԁ": "d", "ԛ": "q", "ԝ": "w", "һ": "h", "ӏ": "l", "ь": "b",
    "к": "k", "м": "m", "т": "t", "в": "b", "н": "h", "г": "r", "п": "n",
    "α": "a", "ο": "o", "ρ": "p", "ν": "v", "τ": "t", "κ": "k", "ι": "i", "υ": "u",
    "ε": "e", "η": "n", "γ": "y", "χ": "x", "ω": "w",
    "ı": "i", "ł": "l", "ø": "o", "đ": "d", "ɡ": "g", "ɑ": "a", "ɩ": "i", "ʟ": "l",
})
# Then letters and digits of our own that look alike.
SWAPS = (("rn", "m"), ("vv", "w"), ("0", "o"), ("1", "l"), ("i", "l"), ("3", "e"),
         ("5", "s"), ("4", "a"), ("8", "b"))
# Words that fake senders like to glue to a name.
LURES = {"account", "accounts", "alert", "alerts", "billing", "center", "help", "id", "info",
         "login", "mail", "notice", "online", "pay", "payment", "payments", "portal",
         "secure", "security", "service", "services", "signin", "support", "team", "update",
         "verify", "verification"}
# Words around a company's name, as in "Kundenservice Northbank" or "Northbank Rewards Team".
AROUND = LURES | {
    "a", "at", "by", "from", "my", "of", "our", "the", "to", "welcome", "with", "your",
    "app", "benefits", "bonus", "care", "club", "customer", "customers", "deals", "delivery", "email",
    "gift", "giveaway", "group", "member", "membership", "message", "news", "newsletter", "no", "notification",
    "notifications", "offer", "offers", "official", "order", "orders", "partner", "partners", "program", "reply",
    "reward", "rewards", "savings", "shipping", "shop", "store", "survey", "winner", "winners",
    "aktion", "benachrichtigung", "benachrichtigungen", "das", "der", "die", "ihr", "kunden", "kundendienst",
    "kundenservice", "nachricht", "sicherheit", "team", "treueprogramm", "von",
    "bericht", "de", "het", "klantenservice", "mijn", "uw", "van",
    "client", "clients", "du", "le", "les", "mon", "votre",
    "alerta", "atendimento", "atencion", "aviso", "cliente", "clientes", "da", "del", "do", "el", "financeiro", "fatura",
    "mi", "minha", "notificacao", "seguridad", "servicio", "servico", "suporte", "tu",
    "assistenza", "servizio", "clienti", "tuo"}
# Anyone can get a free address under these names within minutes.
FREE_NAMES = {"firebaseapp.com", "onmicrosoft.com"}
RESERVED = {"example", "test", "invalid", "localhost"}  # RFC 2606, for made-up names


def _lines(name):
    for line in (DATA / name).read_text(encoding="utf-8").splitlines():
        line = line.partition("#" if name.endswith(".txt") else "//")[0].strip()
        if line:
            yield line.lower()


@functools.lru_cache(None)
def _suffixes():
    return frozenset(_lines("public_suffix_list.dat"))


@functools.lru_cache(None)
def _endings():
    """The last part of every suffix. The list has ac.za and *.bd, but no za and no bd."""
    return frozenset(suffix.rpartition(".")[2] for suffix in _suffixes())


@functools.lru_cache(None)
def shared_endings():
    """Places where anyone can open a page or a shop, such as github.io.

    They are the second half of the list, which the owners of these names wrote."""
    text = (DATA / "public_suffix_list.dat").read_text(encoding="utf-8")
    lines = text.partition("===BEGIN PRIVATE DOMAINS===")[2].lower().splitlines()
    return frozenset(line.strip().removeprefix("*.") for line in lines if line.strip() and line[:2] != "//")


@functools.lru_cache(None)
def known_names():
    return tuple(_lines("known-names.txt"))


@functools.lru_cache(None)
def companies():
    """deutschebank -> db.com, for the long list from Wikidata and a few offices."""
    return dict(line.split() for name in ("company-names.txt", "offices.txt") for line in _lines(name))


@functools.lru_cache(None)
def lists_from():
    """The day of the long list, which its first lines give."""
    top = (DATA / "company-names.txt").read_text(encoding="utf-8")[:1000]
    hit = re.search(r"Wikidata, (\d{1,2} \w+ \d{4})", top)
    return datetime.datetime.strptime(hit[1], "%d %B %Y").date() if hit else None


class Index:
    """Finds look-alikes among thousands of names, without comparing with each of them.

    The long list has many small and short names, so only the clear tricks count."""

    def __init__(self, sites):
        self.sites = {owner(site) for site in sites}
        self.labels, self.shapes = {}, {}
        for site in sorted(self.sites, reverse=True):
            label = _split(site)[0]
            self.labels[label] = site
            self.shapes[shape(label)] = site

    def find(self, domain, words=True):
        """Returns (the real name, the reason) or None. Without words, name-login and such don't count."""
        name, ending = _split(domain)
        if not name or owner(domain) in self.sites or name in self.labels:
            return None
        site = self.shapes.get(shape(name))
        # Four letters are too few to say much, except if everything else is the same.
        if site and (len(name) > 4 or len(name) == 4 and ending in ("com", _split(site)[1])):
            return site, "it swaps letters for others that look the same"
        front = readable(domain).split(".")[:-len(ending.split(".")) - 1]
        for start in range(len(front)):
            for size in (2, 3):
                site = ".".join(front[start:start + size])
                if size == 2 and front[start + 1:start + 2] == ["com"]:  # lidl.com, if we only know lidl.de
                    site = self.labels.get(front[start], site)
                if site in self.sites and len(front[start]) > 2:
                    return site, f"it has \"{site}\" in front, but it belongs to {owner(domain)}"
        first, _, last = name.rpartition("-")
        for word, other in ((last, first), (first, last)):
            if words and word in LURES and len(other) > 3 and other in self.labels:
                return self.labels[other], f"it adds the word \"{word}\" to the name"
        return None


@functools.lru_cache(None)
def company_index():
    return Index(companies().values())


@functools.lru_cache(None)
def _companies():
    """apple.com -> all names on its line, because they belong to one company."""
    return {name: line.split() for line in _lines("same-company.txt") for name in line.split()}


def same_company(a, b):
    return same_owner(a, b) or owner(b) in _companies().get(owner(a), ())


@functools.lru_cache(None)
def free_mail():
    return frozenset(_lines("free-mail.txt"))


def readable(domain):
    """xn--mnchen-3ya.example becomes münchen.example, and small letters."""
    labels = []
    for label in unicodedata.normalize("NFKC", domain).lower().strip(".").split("."):
        if label.startswith("xn--"):
            try:
                label = label[4:].encode("ascii").decode("punycode")
            except (UnicodeError, ValueError, OverflowError):
                pass
        labels.append(label)
    return ".".join(labels)[:255]


def shown(domain):
    """For the report. Adds the written form if the name has letters from elsewhere."""
    name = readable(domain)
    if name.isascii():
        return name
    written = ".".join(label if label.isascii() else "xn--" + label.encode("punycode").decode("ascii")
                       for label in name.split("."))
    return f"{name} (written {written})"


@functools.lru_cache(4096)
def _split(domain):
    """Returns the owner's part and the ending, such as ("northbank", "co.uk")."""
    labels = readable(domain).split(".")
    size = 1
    for start in range(len(labels)):
        rest = ".".join(labels[start:])
        if "!" + rest in _suffixes():
            size = len(labels) - start - 1
            break
        if rest in _suffixes() or "*." + ".".join(labels[start + 1:]) in _suffixes():
            size = len(labels) - start
            break
    if size >= len(labels):
        return "", ".".join(labels)
    return labels[-size - 1], ".".join(labels[-size:])


@functools.lru_cache(4096)
def owner(domain):
    """The part of a domain name that somebody registered: a.b.example.com -> example.com.

    RFC 9989 finds this by asking DNS. This tool never goes online, so it uses the
    Public Suffix List, as RFC 7489 did.
    """
    if not domain or re.fullmatch(r"\[.*\]|[\d.]+", domain):
        return domain
    label, ending = _split(domain)
    return f"{label}.{ending}" if label else ending


def same_owner(a, b):
    return bool(a and b) and owner(a) == owner(b)


def is_free_mail(domain):
    return readable(domain) in free_mail()


def looks_like_a_domain(text):
    """True for northbank.example, but not for "J.R" or "v2.0"."""
    last = text.rpartition(".")[2].lower()
    return "." in text and (last in _endings() or last in RESERVED)


def without_accents(text):
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def _plain(text):
    """Without accents, and with letters from other alphabets turned into ours."""
    text = unicodedata.normalize("NFKD", text.lower().translate(TWINS))
    return "".join(c for c in text if not unicodedata.combining(c)).translate(TWINS)


@functools.lru_cache(4096)
def shape(text):
    """How a word looks from a distance. Two words with one shape are easy to mix up."""
    text = _plain(text)
    for old, new in SWAPS:
        text = text.replace(old, new)
    return text


def foreign_letters(text):
    """True if some letters come from another alphabet, so not for accents such as é."""
    return any(c.isalpha() and unicodedata.name(c, "?").split()[0] in ("CYRILLIC", "GREEK", "ARMENIAN", "CHEROKEE", "TAI", "NEW", "LISU", "COPTIC")
               for c in text)


def mixed_alphabets(domain):
    """Finds a name that mixes our letters with Cyrillic or Greek ones."""
    for label in readable(domain).split("."):
        kinds = {unicodedata.name(c, "?").split()[0] for c in label if c.isalpha()}
        if "LATIN" in kinds and kinds & {"CYRILLIC", "GREEK", "ARMENIAN", "CHEROKEE"}:
            return label
    return ""


def one_slip(a, b):
    """True if one letter was added, left out, changed, or swapped with the next one."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        wrong = [i for i in range(len(a)) if a[i] != b[i]]
        if len(wrong) == 1:
            i = wrong[0]
            return not (a[i].isdigit() and b[i].isdigit())  # mail1 and mail2 are fine
        return (len(wrong) == 2 and wrong[1] == wrong[0] + 1
                and a[wrong[0]] == b[wrong[1]] and a[wrong[1]] == b[wrong[0]])
    short, long = sorted((a, b), key=len)
    return any(long[:i] + long[i + 1:] == short for i in range(len(long)))


def lookalike(domain, real):
    """Does this domain try to look like the real one? Returns (strong, reason) or None."""
    if not domain or not real or same_owner(domain, real):
        return None
    name, ending = _split(domain)
    real_name, real_ending = _split(real)
    if not name or not real_name:
        return None
    whole = f"{real_name}.{real_ending}"

    if name == real_name:
        if len(ending.rpartition(".")[2]) == 2:
            return None  # a country ending. Many companies have one for each country.
        return False, f"it has the same name with another ending, .{ending}"
    dotted = "." + readable(domain) + "."
    if f".{whole}." in dotted or f".{whole.replace('.', '-')}." in dotted:
        return True, f"it has \"{whole}\" in front, but it belongs to {owner(domain)}"
    if len(real_name) >= 3 and shape(name) == shape(real_name):
        if _plain(name) == _plain(real_name) and not mixed_alphabets(name) and not name.isascii() \
                and all("LATIN" in unicodedata.name(c, "") for c in name if c.isalpha()):
            return False, "only an accent is different"
        return True, "it swaps letters for others that look the same"
    if len(real_name) >= 6 and one_slip(name, real_name):
        return False, "only one letter is different"
    if len(real_name) >= 5:
        for word in LURES:
            if name in (f"{real_name}-{word}", f"{word}-{real_name}",
                        f"{real_name}{word}", f"{word}{real_name}"):
                return False, f"it adds the word \"{word}\" to the name"
    return None
