"""The people you deal with: a list or a folder of old emails that you give it.

Only names and addresses are read, only for this one check, and nothing is saved.
"""

import re
import unicodedata
from pathlib import Path

from . import domains
from .headers import ADDRESS, MAX_BYTES, NotAnEmail, addresses, load, parse

MAX_FILES = 20000
MAX_PEOPLE = 50000
TITLES = {"mr", "mrs", "ms", "dr", "prof", "ing", "sir", "mdm"}


class People:
    def __init__(self):
        self.names = {}       # address -> the name as it was written
        self.domains = set()  # who they work for. No free mail services.
        self._places = {}     # the words of a name -> addresses

    def add(self, name, address):
        address = address.lower().strip(".")
        domain = address.rpartition("@")[2]
        if len(self.names) >= MAX_PEOPLE or not domains.looks_like_a_domain(domain):
            return
        self.names[address] = self.names.get(address) or name.strip()[:100]
        if "@" in address and not domains.is_free_mail(domain):
            self.domains.add(domains.owner(domain))
        key = words(name)
        if len(key) > 1:
            self._places.setdefault(key, set()).add(address)

    def called(self, name):
        """The addresses that somebody with this name uses."""
        return sorted(self._places.get(words(name), ()))


def words(name):
    """Tan, Jo -> the same as Jo Tan. One word alone is not enough to know somebody."""
    plain = domains.without_accents(unicodedata.normalize("NFKC", name)).lower()
    plain = re.sub(r"\(.*?\)|\bvia \w+.*", " ", plain)
    return tuple(sorted(w for w in re.findall(r"[^\W\d_]+", plain) if w not in TITLES))


def from_text(text):
    people = People()
    for line in text.splitlines():
        line = line.partition("#")[0].strip()[:1000]
        found = ADDRESS.search(line)
        if found:
            name = re.sub(r"[\"'<>,;\t|]+", " ", line[:found.start()] or line[found.end():])
            people.add(" ".join(name.split()), found[0])
        elif re.fullmatch(r"[\w-]+(\.[\w-]+)+", line) and domains.looks_like_a_domain(line):
            people.domains.add(domains.owner(line.lower()))
    return people


def read(path):
    """A text file with one person in each line, or a folder with .eml or .msg files."""
    people, path = People(), Path(path)
    if not path.is_dir():
        with open(path, "rb") as file:
            return from_text(load(file).decode("utf-8", "replace"))
    for number, file in enumerate(sorted(p for p in path.rglob("*") if p.suffix.lower() in (".eml", ".msg"))):
        if number >= MAX_FILES:
            break
        try:
            with open(file, "rb") as stream:
                mail = parse(load(stream)[:MAX_BYTES], cut=True)
        except (NotAnEmail, OSError):
            continue
        for value in mail.all("from")[:1]:
            for person in addresses(value)[:1]:
                if person.address:
                    people.add(person.name, person.address)
    return people


def in_text(text, limit=200):
    """The addresses in a text. It only looks around each @, so a long text can't make it slow."""
    found = []
    for hit in re.finditer("@", text):
        front = re.search(r"[\w.+-]{1,64}$", text[max(0, hit.start() - 64):hit.start()], re.A)
        back = re.match(r"[\w-]{1,63}(?:\.[\w-]{1,63}){1,6}", text[hit.end():hit.end() + 255])
        if front and back:
            found.append(f"{front[0]}@{back[0]}".lower())
            if len(found) >= limit:
                break
    return found


def mailbox_lookalike(address, real):
    """jo.supp1ier@freemail.example and jo.supplier@freemail.example"""
    local, _, domain = address.lower().rpartition("@")
    other, _, real_domain = real.lower().rpartition("@")
    if domain != real_domain or local == other or min(len(local), len(other)) < 5:
        return ""
    if domains.shape(local) == domains.shape(other):
        return "it swaps letters for others that look the same"
    if re.sub(r"[\W_]", "", local) == re.sub(r"[\W_]", "", other):
        return "only a dot or a line is different"
    return "only one letter is different" if len(other) >= 7 and domains.one_slip(local, other) else ""
