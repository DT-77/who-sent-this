"""Shows a report as text, as a web page or as JSON."""

import json
import textwrap
from html import escape

from .headers import show
from .judge import GOOD, NOTE, STRONG, WEAK

LABELS = {STRONG: "Strong", WEAK: "Weak", GOOD: "Good", NOTE: "Note"}

# Nothing may load or run in the page, even if a mistake let something through.
RULES = "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"
STYLE = """
body { font: 16px/1.55 "Segoe UI", system-ui, sans-serif; color: #1c2430; background: #fff; max-width: 860px; margin: 0 auto; padding: 32px 20px 60px; }
h1 { font-size: 30px; line-height: 1.2; margin: 4px 0 8px; }
h2 { font-size: 21px; margin: 34px 0 10px; }
h3 { font-size: 18px; margin: 0 0 4px; }
p { margin: 6px 0; }
p, li, h1, h3, td, dd { overflow-wrap: anywhere; }
ul, ol { margin: 6px 0; padding-left: 22px; }
li { margin: 5px 0; }
.quiet { color: #56616f; font-size: 14px; }
.top { color: #1a56c4; font-weight: 600; margin: 0; }
dl { display: grid; grid-template-columns: max-content 1fr; gap: 2px 14px; margin: 14px 0; }
dt { color: #56616f; } dd { margin: 0; }
article { border: 1px solid #d5dce6; border-left: 5px solid #a9bfe6; border-radius: 6px; padding: 14px 18px; margin: 12px 0; }
article.strong { border-left-color: #1a56c4; }
h3 em { font-style: normal; font-size: 13px; padding: 2px 8px; border-radius: 4px; margin-right: 6px; background: #e8effb; color: #1a56c4; vertical-align: 2px; }
.strong h3 em { background: #1a56c4; color: #fff; }
pre { font: 13px/1.5 Consolas, "DejaVu Sans Mono", monospace; background: #f3f6fb; border-radius: 4px; padding: 8px 10px; margin: 6px 0; white-space: pre-wrap; overflow-wrap: anywhere; }
summary { color: #1a56c4; cursor: pointer; font-size: 14px; }
table { border-collapse: collapse; width: 100%; font-size: 15px; }
th { text-align: left; color: #56616f; font-weight: 600; font-size: 14px; }
th, td { border-bottom: 1px solid #d5dce6; padding: 7px 10px 7px 0; vertical-align: top; }
td b { color: #1a56c4; }
@media print { details { display: none; } }
"""


def _route(report):
    """The way of the email, from the sender to you."""
    rows = []
    for hop in reversed(report.route.hops):
        rows.append((
            hop.time.strftime("%d %b %Y, %H:%M UTC") if hop.time else "no time",
            show(hop.checked or hop.sender or "", 80) + (f" [{hop.ip}]" if hop.ip else ""),
            show(hop.by or "a server without a name", 80),
            hop.believed))
    return rows


def _where(report):
    route = report.route
    if not route.hops:
        return "The lines that show the route are missing."
    service = show(route.service or route.hops[0].by, 80)
    text = f"Your mail service seems to be {service}. " if service else "Your mail service left no name. "
    if route.entry:
        came = route.entry.ip or show(route.entry.sender, 80) or "an unknown address"
        text += f"It got the email from {came}. The sender could have made up everything before that."
    else:
        text += "The email seems to have stayed inside it the whole way."
    return text


def _asked(report):
    if report.asked is None:
        return "Nothing was sent anywhere."
    names = ", ".join(show(name, 80) for name in report.asked) or "nothing"
    return f"Public services were asked about these names, and got nothing else: {names}."


def as_text(report):
    out = []

    def write(text, first="", rest=None):
        out.append(textwrap.fill(text, 84, initial_indent=first, break_on_hyphens=False,
                                 subsequent_indent=" " * len(first) if rest is None else rest))

    out += ["", report.headline.upper(), ""]
    write(f"{report.sure}. {report.sure_why}")
    out.append("")
    write(f"{report.sender_name} <{report.sender or 'no address'}>".strip(), "From:     ")
    write(report.subject or "(none)", "Subject:  ")
    out += ["", "WHY", ""]
    for finding in report.of(STRONG, WEAK, GOOD):
        write(finding.title, f"  [{LABELS[finding.strength]}] ", " " * 4)
        write(finding.text, "    ")
        if finding.maybe:
            write("Honest reason: " + finding.maybe, "    ")
        out.append("")
    for finding in report.of(NOTE):
        write(f"{finding.title}. {finding.text}", "  - ")
    out += ["", "WHICH LINES CAN BE BELIEVED", ""]
    write(_where(report), "  ")
    if report.route.results:
        write("The check results: " + report.route.why, "  ")
    out += ["", "WHAT TO DO", ""]
    for step in report.todo:
        write(step, "  - ")
    out += ["", "KEEP IN MIND", ""]
    for limit in report.limits:
        write(limit, "  - ")
    if report.asked is not None:
        out.append("")
        write(_asked(report), "  ")
    return "\n".join(out) + "\n"


def as_html(report, source=""):
    e = lambda text: escape(str(text), quote=True)
    out = [f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{e(RULES)}">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="format-detection" content="telephone=no, email=no, address=no">
<title>Who sent this?</title>
<style>{STYLE}</style>
</head>
<body>
<p class="top">Who sent this?{" " + e(source) if source else ""}</p>
<h1>{e(report.headline)}</h1>
<p><b>{e(report.sure)}.</b> {e(report.sure_why)}</p>
<dl>
<dt>Name shown</dt><dd>{e(report.sender_name or "(none)")}</dd>
<dt>Address shown</dt><dd>{e(report.sender or "(none)")}</dd>
<dt>Subject</dt><dd>{e(report.subject or "(none)")}</dd>
</dl>
<h2>What to do</h2>
<ul>"""]
    out += [f"<li>{e(step)}</li>" for step in report.todo]
    out.append("</ul>\n<h2>Why</h2>")
    for f in report.of(STRONG, WEAK, GOOD):
        out.append(f'<article class="{f.strength}"><h3><em>{LABELS[f.strength]}</em> {e(f.title)}</h3>'
                   f"<p>{e(f.text)}</p>")
        if f.maybe:
            out.append(f'<p class="quiet"><b>Could be honest:</b> {e(f.maybe)}</p>')
        if f.proof:
            out.append("<details><summary>Show the lines</summary>"
                       + "".join(f"<pre>{e(p)}</pre>" for p in f.proof) + "</details>")
        out.append("</article>")
    notes = report.of(NOTE)
    if notes:
        out.append("<ul>" + "".join(f"<li><b>{e(n.title)}.</b> {e(n.text)}</li>" for n in notes) + "</ul>")
    out.append(f"<h2>Which lines can be believed</h2>\n<p>{e(_where(report))}</p>")
    if report.route.results:
        out.append(f"<p><b>The check results:</b> {e(report.route.why)}</p>")
    rows = _route(report)
    if rows:
        out.append("<table><tr><th>Time</th><th>From</th><th>To</th><th>Written by</th></tr>")
        for time, sender, by, believed in rows:
            who = "<b>Your mail service</b>" if believed else "Unknown, could be made up"
            out.append(f"<tr><td>{e(time)}</td><td>{e(sender) or '-'}</td><td>{e(by)}</td><td>{who}</td></tr>")
        out.append("</table>")
    out.append("<h2>Keep in mind</h2>\n<ul>" + "".join(f"<li>{e(x)}</li>" for x in report.limits) + "</ul>")
    out.append(f'<p class="quiet">This page was made on this computer. {e(_asked(report))}</p>'
               "\n</body>\n</html>\n")
    return "\n".join(out)


def as_data(report):
    """Everything in the report, for other programs and for the page in the browser."""
    return {
        "answer": report.answer, "headline": report.headline, "sure": report.sure,
        "sure_why": report.sure_why, "from": report.sender, "name": report.sender_name,
        "mail_service": show(report.route.service, 100),
        "entry_ip": report.route.entry.ip if report.route.entry else "",
        "believed_results": [f"{r.method}={r.result}" for r in report.route.results],
        "asked_about": report.asked or [], "what_to_do": report.todo, "keep_in_mind": report.limits,
        "subject": report.subject, "which_lines": _where(report),
        "why_believed": report.route.why if report.route.results else "",
        "route": [dict(zip(("time", "from", "to", "believed"), row)) for row in _route(report)],
        "findings": [{"strength": f.strength, "title": f.title, "text": f.text,
                      "maybe": f.maybe, "proof": f.proof} for f in report.findings],
    }


def as_json(report):
    return json.dumps(as_data(report), indent=2, ensure_ascii=True)
