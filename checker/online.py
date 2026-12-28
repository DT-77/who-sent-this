"""Asks public services about a name. It is only used with --online.

Only names such as northbank.example leave the computer: never the text, the subject,
an address or a link. It also never contacts a server that the email names. It asks:

  - dns.google               for the key of a signature, and for mail servers
  - data.iana.org            for the list of offices that register names
  - one of those offices     for the day on which a name was registered
  - login.microsoftonline.com  for whom a Microsoft account belongs to
"""

import json
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

from . import domains

MAX_ANSWER = 2 * 1024 * 1024
MAX_QUESTIONS = 30
SECONDS = 8        # for one question
ALL_SECONDS = 60


class _HttpsOnly(urllib.request.HTTPRedirectHandler):
    max_redirections = 3

    def redirect_request(self, request, file, code, message, headers, url):
        if not url.lower().startswith("https://"):
            return None
        return super().redirect_request(request, file, code, message, headers, url)


def _get(url):
    """Returns (status, JSON). Status 0 means that nobody answered."""
    request = urllib.request.Request(url, headers={
        "User-Agent": "who-sent-this", "Accept": "application/json, application/rdap+json"})
    try:
        with urllib.request.build_opener(_HttpsOnly).open(request, timeout=SECONDS) as answer:
            return answer.status, json.loads(answer.read(MAX_ANSWER))
    except urllib.error.HTTPError as problem:
        return problem.code, None
    except (OSError, ValueError, RecursionError):
        return 0, None


def written(name):
    """The form for the internet, or "" if this can't be a name."""
    name = domains.readable(name)
    try:
        name = ".".join(label if label.isascii() else "xn--" + label.encode("punycode").decode("ascii")
                        for label in name.split("."))
    except UnicodeError:
        return ""
    fine = re.fullmatch(r"(?!-)[a-z0-9_-]{1,63}(\.[a-z0-9_-]{1,63})+", name)
    return name if fine and len(name) < 254 and not re.fullmatch(r"[\d.]+", name) else ""


class Online:
    def __init__(self, get=_get):
        self.get = get
        self.answers = {}
        self.names = []      # what was asked about, for the report
        self.silent = False  # somebody didn't answer, so something may be missing
        self.end = 0

    def _ask(self, url, name=""):
        if url not in self.answers:
            self.end = self.end or time.monotonic() + ALL_SECONDS
            if len(self.answers) >= MAX_QUESTIONS or time.monotonic() > self.end:
                self.silent = True
                return 0, None
            if name and name not in self.names:
                self.names.append(name)
            self.answers[url] = self.get(url)
            if self.answers[url][0] in (0, 429) or self.answers[url][0] >= 500:
                self.silent = True
        return self.answers[url]

    def _dns(self, name, kind):
        """A list of answers, or None if nobody could be asked."""
        name = written(name)
        if not name:
            return []
        status, answer = self._ask(f"https://dns.google/resolve?name={name}&type={kind}", name)
        if not isinstance(answer, dict) or answer.get("Status") not in (0, 3):
            return None
        number = {"TXT": 16, "MX": 15, "NS": 2}[kind]
        return [str(a.get("data", "")) for a in answer.get("Answer") or [] if a.get("type") == number]

    def txt(self, name):
        answers = self._dns(name, "TXT")
        # Long texts come in several quoted pieces.
        return answers and ["".join(re.findall(r'"([^"]*)"', a)) if a.startswith('"') else a for a in answers]

    def mail_servers(self, name):
        return [a.split()[-1].rstrip(".").lower() for a in self._dns(name, "MX") or [] if a.split()]

    def name_servers(self, name):
        """Empty if nobody owns the name, and None if nobody answered."""
        return self._dns(name, "NS")

    def registered(self, name):
        """The day on which somebody registered this name, "gone" if nobody owns it, or None."""
        name = written(domains.owner(name))
        ending, office = name.rpartition(".")[2], ""
        if not name or name in domains.shared_endings():
            return None
        _, offices = self._ask("https://data.iana.org/rdap/dns.json")
        try:
            for endings, places in offices["services"]:
                if ending in endings:
                    office = next(p for p in places if p.startswith("https://"))
        except (TypeError, KeyError, ValueError, StopIteration):
            return None
        if not office:
            return None  # .de and .io, for example, don't publish it this way
        status, answer = self._ask(f"{office.rstrip('/')}/domain/{name}", name)
        if status == 404:
            return "gone"
        try:
            day = next(e["eventDate"] for e in answer["events"] if e.get("eventAction") == "registration")
            return datetime.fromisoformat(day[:10]).replace(tzinfo=timezone.utc)
        except (TypeError, KeyError, ValueError, StopIteration, AttributeError):
            return None

    def microsoft_customer(self, name):
        """The number of the Microsoft customer who owns this name, or ""."""
        name = written(name)
        status, answer = self._ask(f"https://login.microsoftonline.com/{name}/v2.0/.well-known/"
                                   "openid-configuration", name) if name else (0, None)
        hit = re.match(r"https://[^/]+/([0-9a-f-]{36})/", str(answer.get("issuer"))) if isinstance(answer, dict) else None
        return hit[1] if hit else ""
