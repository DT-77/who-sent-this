#!/usr/bin/env python3
"""Reads an email like a suspicious postman, and explains whether the sender looks fake."""

import argparse
import re
import sys
import webbrowser
from pathlib import Path

sys.dont_write_bytecode = True

from checker import headers, judge, people, report, text  # noqa: E402

PASTE = """Paste the email, or only its headers, here. When you are done, press {keys}.
"""


def main():
    options = argparse.ArgumentParser(
        prog="who_sent_this.py", description=__doc__,
        epilog="Without --online, nothing leaves this computer. Links and files are never opened.")
    options.add_argument("file", nargs="?", help="an .eml or .msg file, or - to read what another program "
                         "sends. Without it, you can paste the headers.")
    options.add_argument("--open", action="store_true", help="make a web page and open it")
    options.add_argument("--html", metavar="FILE", help="save the web page here")
    options.add_argument("--json", action="store_true", help="answer in JSON, for other programs")
    options.add_argument("--known", metavar="NAME", action="append", default=[],
                         help="a domain that you deal with, such as your bank's. Look-alikes of "
                         "it are reported. Can be used more than once")
    options.add_argument("--contacts", metavar="PLACE", help="the people you deal with: a text file with one "
                         "address in each line, or a folder with old emails from them. Shows if somebody "
                         "copies a supplier, a colleague or your boss")
    options.add_argument("--trust", metavar="NAME", action="append", default=[],
                         help="your own mail service or its filter, if the report names the wrong "
                         "one. Can be used more than once")
    options.add_argument("--online", action="store_true", help="also check the signature, the age of the "
                         "names and Microsoft accounts. It asks public services about names such as "
                         "northbank.example, and sends nothing else")
    options.add_argument("--before", metavar="FILE", help="an older email from the same sender. Shows if "
                         "this one was written in another way, as from a stolen account")
    options.add_argument("--inside", action="store_true", help="check the email that is attached to this one")
    options.add_argument("--headers-only", action="store_true", help="don't look at the text, links and files")
    options.add_argument("--my-company", metavar="NAME", help="no email needed: checks if somebody can send in the name "
                         "of your company, such as northbank.example. It asks public lists on the internet")
    args = options.parse_args()
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")

    if args.my_company:
        from checker import company
        from checker.online import Online
        points = company.check(args.my_company, Online())
        if not points:
            sys.exit("This isn't the name of a company's website, such as northbank.example.")
        print(company.as_text(args.my_company, points))
        return
    try:
        if args.file in (None, "-"):
            if args.file is None and sys.stdin.isatty():
                keys = "Ctrl+Z and Enter" if sys.platform == "win32" else "Ctrl+D"
                print(PASTE.format(keys=keys), file=sys.stderr)
            data = headers.load(sys.stdin.buffer)
        else:
            with open(args.file, "rb") as file:
                data = headers.load(file)
        if args.inside:
            inside = text.read(data).inside
            if not inside:
                sys.exit("There is no email attached to this one.")
            data = inside[0] if inside[0][:1].strip() else inside[0].lstrip()
        before = None
        if args.before:
            with open(args.before, "rb") as file:
                before = headers.parse(headers.load(file)[:headers.MAX_BYTES])
        if args.headers_only:
            data = re.split(rb"\r?\n\r?\n", data.lstrip(), maxsplit=1)[0]
        contacts = None
        if args.contacts:
            contacts = people.read(args.contacts)
            if not contacts.names and not contacts.domains:
                sys.exit("There are no addresses in these contacts.")
        online = None
        if args.online:
            from checker.online import Online  # the only part that can open a connection
            online = Online()
        result = judge.read(data, known=args.known, trusted=args.trust, online=online, before=before,
                            people=contacts)
    except headers.NotAnEmail as problem:
        sys.exit(f"{problem}")
    except OSError as problem:
        sys.exit(f"The file can't be opened: {problem.strerror}")

    print(report.as_json(result) if args.json else report.as_text(result))
    page = args.html or ("report.html" if args.open else "")
    if page:
        page = Path(page).resolve()
        page.write_text(report.as_html(result), encoding="utf-8")
        print(f"The page is saved as {page}", file=sys.stderr)
        if args.open:
            webbrowser.open(page.as_uri())


if __name__ == "__main__":
    main()
