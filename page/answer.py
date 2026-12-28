"""The part between the page and the checker. It runs in the browser of the reader, and in build_page.py."""

import io
import json

from checker import headers, judge, people, report, text

CAPITALS = {"dkim": "DKIM", "spf": "SPF", "arc": "ARC", "mime": "MIME", "id": "ID"}
MAX_LINES = 120
MAX_LETTERS = 1500  # of one line


def check(data, contacts="", inside=False):
    """Returns what the page shows, as JSON. data is the whole email as bytes."""
    try:
        mail = headers.load(io.BytesIO(bytes(data)))
        if inside:
            attached = text.read(mail).inside
            if not attached:
                raise headers.NotAnEmail("There is no email attached to this one.")
            mail = attached[0] if attached[0][:1].strip() else attached[0].lstrip()
        # The page has one box for people and companies. A line without an address is a company.
        known = [line.strip() for line in contacts.splitlines() if line.strip() and not set("@#") & set(line)]
        result = judge.read(mail, people=people.from_text(contacts), known=known)
    except headers.NotAnEmail as problem:
        return json.dumps({"problem": str(problem)})
    data = report.as_data(result)
    for finding in data["findings"]:  # the page has a button for that
        finding["text"] = finding["text"].replace(" with --inside", " too").replace(", then use --inside", "")
    data["lines"] = lines(mail, result)
    data["inside"] = bool(text.read(mail).inside)
    return json.dumps(data)


def lines(data, result):
    """Every hidden line, who wrote it, and which findings point at it."""
    mail = headers.parse(data[:headers.MAX_BYTES], cut=True)
    hops, checks, last = iter(result.route.hops), iter(result.route.lines), -1
    believed = []
    # New lines always go on top. So whatever stands above a line of your mail service came later.
    for number, header in enumerate(mail.headers):
        mine = False
        if header.name == "received":
            mine = getattr(next(hops, None), "believed", False)
            last = number if mine else last
        elif header.name == "authentication-results":
            mine = getattr(next(checks, None), "believed", False)
            last = number if mine and not result.route.at_the_end else last
        believed.append(mine)
    out = []
    for number, (header, mine) in enumerate(zip(mail.headers[:MAX_LINES], believed)):
        name = "-".join(CAPITALS.get(word, word.capitalize()) for word in header.name.split("-"))
        value = headers.show(header.value, MAX_LETTERS)
        start = f"{header.name}: {value}"[:200]
        out.append({"name": name, "value": value, "yours": mine or number < last, "findings": [
            place for place, finding in enumerate(result.findings)
            if any(proof[:200].lower().startswith(start.lower()[:len(proof)]) for proof in finding.proof)]})
    return out
