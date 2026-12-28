"""Can somebody send emails in the name of your company? Asks only public lists (DNS)."""

import re

from . import domains
from .online import MAX_QUESTIONS, written

MAX_COPIES = 16
TRICKS = (("l", "i"), ("i", "l"), ("o", "0"), ("l", "1"), ("m", "rn"), ("rn", "m"), ("w", "vv"), ("e", "3"), ("s", "5"))


def copies(domain):
    """The names that a scammer would try first: one trick at a time."""
    label, dot, ending = domains.owner(domain).partition(".")
    found = []
    for old, new in TRICKS:
        for hit in re.finditer(re.escape(old), label):
            found.append(label[:hit.start()] + new + label[hit.end():] + dot + ending)
    found += [f"{label}-{word}{dot}{ending}" for word in ("group", "invoice", "payments")]
    if ending != "com":
        found.append(label + ".com")
    return [name for name in dict.fromkeys(found) if written(name) and not domains.same_company(name, domain)][:MAX_COPIES]


def _tags(text):
    return {k.strip().lower(): v.strip().lower() for k, _, v in (part.partition("=") for part in text.split(";"))}


def check(domain, online):
    """Returns ("good", "bad" or "open", title, text) for each point."""
    domain = written(domain.strip().lower().rpartition("@")[2].rstrip("."))
    if not domain or domain in domains._suffixes():
        return []
    out, own = [], domains.owner(domain)

    records, place = online.txt(f"_dmarc.{domain}"), domain
    if records == [] and own != domain:
        records, place = online.txt(f"_dmarc.{own}"), own
    rules = [r for r in records or () if re.match(r"v\s*=\s*dmarc1\b", r, re.I)]
    if records is None:
        out.append(("open", "DMARC couldn't be read", "Nobody answered. Try again later."))
    elif not rules:
        out.append(("bad", "Anyone can write as " + domain, "There is no DMARC rule, so mail services aren't told to stop "
                    f"copies. Begin with a text record at _dmarc.{own}: v=DMARC1; p=none; rua=mailto:(your mailbox)"))
    elif len(rules) > 1:
        out.append(("bad", "There are two DMARC rules", "Mail services then ignore both. Delete one."))
    else:
        tags = _tags(rules[0])
        policy = tags.get("sp", tags.get("p", "none")) if place != domain else tags.get("p", "none")
        if tags.get("t") == "y" and policy != "none":
            out.append(("bad", "The DMARC rule is only a test", "It has t=y, so mail services are asked not to apply it yet."))
        elif policy == "reject":
            out.append(("good", "Copies are refused", "The DMARC rule says p=reject. Nearly all mail services follow it."))
        elif policy == "quarantine":
            out.append(("good", "Copies go to the spam folder", "The DMARC rule says p=quarantine. p=reject is stronger."))
        else:
            out.append(("bad", "Copies still arrive", "The DMARC rule says p=none: only watch. Read the reports for some weeks, "
                        "set up every service that sends for you, and then change it to quarantine and reject."))
        if "rua" not in tags:
            out.append(("open", "You get no reports", "Without rua=mailto:... in the rule, you don't hear who sends in your name."))

    texts = online.txt(domain)
    rules = [t for t in texts or () if re.match(r"v=spf1(?:\s|$)", t, re.I)]
    if texts is None:
        out.append(("open", "SPF couldn't be read", "Nobody answered. Try again later."))
    elif not rules:
        out.append(("bad", "There is no list of allowed servers", "Add an SPF record. If this name never sends emails: v=spf1 -all"))
    elif len(rules) > 1:
        out.append(("bad", "There are two SPF lists", "Then none of them counts. Put them together into one."))
    elif re.search(r"(?:^|\s)\+?all\b", rules[0], re.I):
        out.append(("bad", "The list allows every server in the world", "It ends with +all. Change that to -all or ~all."))
    elif re.search(r"\s[-~]all\b|\sredirect=", rules[0], re.I):
        out.append(("good", "There is a list of allowed servers", rules[0][:200]))
    else:
        out.append(("bad", "The list of allowed servers has no end", "Without -all or ~all, other servers aren't refused."))

    taken, silent = [], False
    for name in copies(domain)[:MAX_QUESTIONS - len(online.answers)]:
        servers = online.name_servers(name)
        silent |= servers is None
        if servers:
            taken.append(name + (" (can get emails)" if any(online.mail_servers(name)) else ""))
    if taken:
        out.append(("open", "Somebody owns names that look like yours",
                    ", ".join(taken) + ". It can be you, or an honest company with a similar name. If not, block them in "
                    "your mail service and tell the people who pay your bills."))
    elif not silent:
        out.append(("good", "The first look-alikes are free", "Nobody owns the names that a scammer would try first. You could "
                    "register the best ones yourself: " + ", ".join(copies(domain)[:3])))
    return out


def as_text(domain, points):
    marks = {"good": "+", "bad": "!", "open": "?"}
    bad = sum(kind == "bad" for kind, _, _ in points)
    head = f"{bad} thing{'s' if bad != 1 else ''} to repair" if bad else "The basics are fine"
    lines = [f"CAN SOMEBODY COPY {domain.upper()}?", "", head + "."]
    for kind, title, text in points:
        lines += ["", f"{marks[kind]} {title}", f"  {text}"]
    return "\n".join(lines + ["", "This doesn't stop look-alikes, or a scammer who got into a real mailbox."])
