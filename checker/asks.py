"""What does the email want? Only the few requests that cost companies the most money.

It looks for English sentences. A match doesn't mean that the email is fake: a real
supplier can have a new bank account. It means that somebody should call first.
"""

import re

BEFORE = r"(?:[\w'’-]+[ ,/]+)"
ACCOUNT = r"(?:bank(?:ing)?|beneficiary|remittance|wire|wiring|direct deposit|payroll|iban|swift)"
DETAILS = r"(?:details?|information|info|accounts?|instructions?|coordinates|particulars|number)"
CHANGE = r"(?:chang(?:e[ds]?|ing)|updat(?:e[ds]?|ing)|amend(?:ed|ing)?|switch(?:ed|ing)?|replac(?:ed?|ing)|modif(?:y|ied)|revis(?:ed?|ing)|mov(?:ed|ing))"

BANK = [re.compile(p, re.I) for p in (
    # Our bank details have changed
    rf"\b{ACCOUNT} {BEFORE}{{0,2}}{DETAILS}\b[^.?!]{{0,60}}?\b(?:has|have|had|is|are|was|were|will|being)\b {BEFORE}{{0,3}}{CHANGE}\b",
    # We have changed our bank account
    rf"\b{CHANGE}(?! in\b) {BEFORE}{{0,4}}{ACCOUNT} {BEFORE}{{0,2}}{DETAILS}\b",
    # Attached is our new bank account information. Not "your new bank account", as a bank writes.
    rf"\b(?:our|my|the|this|company'?s?|supplier'?s?|vendor'?s?|updated|revised) {BEFORE}{{0,2}}(?:new|updated|revised|alternative) {ACCOUNT} {BEFORE}{{0,2}}{DETAILS}\b",
    # Our bank account is under audit
    rf"\b(?:our|my|the) {BEFORE}{{0,3}}(?:{ACCOUNT} )?account\b[^.?!]{{0,40}}\b(?:under|on hold|frozen|blocked|restricted|suspended|unavailable|can(?:no|')t|unable)\b[^.?!]{{0,80}}\b(?:audit|tax|review|maintenance|receiv\w+|payments?|funds?)\b",
    # A change of bank account
    rf"\b(?:(?:a|an|the|any|this|recent) (?:\w+ )?(?:change|update|switch) in|(?:change|update|switch) (?:of|to)) {BEFORE}{{0,4}}{ACCOUNT} {BEFORE}{{0,2}}{DETAILS}\b",
    # Please pay to our new bank account, or into our new account
    rf"\b(?:pay|paid|payments?|transfer(?:red)?|remit(?:ted)?|remittance|wire|send|settle)\b[^.?!]{{0,120}}\b(?:new|updated|different|another|alternative|revised|second) {BEFORE}{{0,3}}{ACCOUNT} {BEFORE}{{0,2}}{DETAILS}\b",
    rf"\b(?:pay|paid|payments?|transfer(?:red)?|remit(?:ted)?|remittance|wire|settle)\b[^.?!]{{0,120}}\b(?:to|into|in) (?:our|my|this|their|the company'?s) (?:new|updated|other|alternative|revised|second) (?:\w+ )?account\b",
)]
GIFT = [re.compile(p, re.I) for p in (
    r"\b(?:need|want|like) (?:you|someone) to\b[^.?!]{0,80}\b(?:buy|purchase|get|pick up)\b[^.?!]{0,60}\bgift ?cards?\b",
    r"\b(?:can|could|would|will) you\b[^.?!]{0,80}\b(?:buy|purchase|get|pick up)\b[^.?!]{0,60}\bgift ?cards?\b",
    # I need your help with buying (Google Play gift cards)
    r"\b(?:need|appreciate|like) (?:your|some|a little) (?:help|assistance)\b[^.?!]{0,60}\b(?:buy|purchas|get)\w*\b[^.?!]{0,60}\bgift ?cards?\b",
    # Send me the photos of the gift cards
    r"\bsend (?:me|us|them)\b[^.?!]{0,60}\b(?:photos?|pictures?|codes?|pins?|snapshots?|numbers?)\b[^.?!]{0,60}\b(?:gift ?)?cards\b",
    r"\bgift ?cards?\b.{0,300}\b(?:scratch|reimburse|redemption codes?|(?:photo|picture|pictures|photos|snap)s? of the (?:cards?|codes?|back))",
    r"\b(?:scratch|reimburse)\w*\b.{0,300}\bgift ?cards?\b",
)]
# The first, harmless message of somebody who plays the boss.
THERE = re.compile(r"\b(?:are you (?:available|at your desk|at work|in the office|on seat)|"
                   r"do you have a (?:moment|minute|second)|(?:need|have) (?:you to )?(?:run |do )?(?:a |an )?(?:quick |urgent |small )"
                   r"(?:task|favou?r|errand|request|assignment))\b", re.I)


def asked(text, limit=20000):
    """Returns (kind, the words that say so) or None. Kinds: bank, gift, there."""
    text = " ".join(text[:limit].split())
    for kind, patterns in (("bank", BANK), ("gift", GIFT)):
        for pattern in patterns:
            hit = pattern.search(text)
            if hit:
                return kind, text[max(0, hit.start() - 40):hit.end() + 40]
    # Only short ones. Friends ask this too, so the caller looks at who is asking.
    hit = THERE.search(text) if len(text) < 700 else None
    return ("there", hit[0]) if hit else None
