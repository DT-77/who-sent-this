"""Builds the page where people can try this in their browser.

    python build_page.py           puts everything into _site/
    python build_page.py --serve   and shows it on this computer

The page runs the same Python files as the program. Pyodide, which is Python for browsers, comes
from its GitHub release once. It's only used if it has the right fingerprint.
"""

import email
import email.policy
import hashlib
import http.server
import json
import shutil
import sys
import tarfile
import urllib.request
import zipfile
from base64 import b64encode
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "page")]
sys.dont_write_bytecode = True

import answer  # noqa: E402

VERSION = "314.0.8"
PYODIDE = f"https://github.com/pyodide/pyodide/releases/download/{VERSION}/pyodide-core-{VERSION}.tar.bz2"
FINGERPRINT = "ff3e5f9d9bc8e98ff30b99515535fc24d375994f47a978c61975d653e162ca37"
NEEDED = ("pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json")
NOTICE = f"""These files are Pyodide {VERSION}, unchanged. It is Python for the browser.
Pyodide: Mozilla Public License 2.0, source at https://github.com/pyodide/pyodide/tree/{VERSION}
Python: PSF License, source at https://github.com/python/cpython
"""
PORT = 8766


def pyodide():
    """Returns the archive, and downloads it only if it isn't here yet."""
    saved = HERE / ".tools" / f"pyodide-core-{VERSION}.tar.bz2"
    if not saved.exists():
        print("Downloading Pyodide, 6.8 MB ...")
        with urllib.request.urlopen(PYODIDE, timeout=120) as reply:
            data = reply.read(50_000_000)
        if hashlib.sha256(data).hexdigest() != FINGERPRINT:
            sys.exit("Pyodide has the wrong fingerprint, so it isn't used.")
        saved.parent.mkdir(exist_ok=True)
        saved.write_bytes(data)
    if hashlib.sha256(saved.read_bytes()).hexdigest() != FINGERPRINT:
        sys.exit(f"{saved} has the wrong fingerprint. Delete it and try again.")
    return saved


def seen(data):
    """What a mail program shows of a made-up email: who, what, the text and the pictures."""
    mail = email.message_from_bytes(data, policy=email.policy.default)
    sender = mail["from"].addresses[0]
    return {"name": sender.display_name, "address": sender.addr_spec, "subject": mail["subject"],
            "text": mail.get_body(("plain",)).get_content().strip(),
            "pictures": [b64encode(part.get_payload(decode=True)).decode() for part in mail.walk()
                         if part.get_content_type() == "image/png"]}


def game():
    """The emails of the game, with the answers that the checker really gives."""
    contacts = (HERE / "page/emails/contacts.txt").read_text(encoding="utf-8")
    out = []
    for item in json.loads((HERE / "page/game.json").read_text(encoding="utf-8")):
        data = (HERE / "page/emails" / f"{item['file']}.eml").read_bytes()
        out.append({**item, "raw": data.decode("utf-8"), "seen": seen(data),
                    "answer": json.loads(answer.check(data, contacts))})
    return out


def build(place=HERE / "_site"):
    shutil.rmtree(place, ignore_errors=True)
    (place / "py").mkdir(parents=True)
    with tarfile.open(pyodide()) as archive:
        for name in NEEDED:
            (place / "py" / name).write_bytes(archive.extractfile(f"pyodide/{name}").read())
    (place / "py" / "NOTICE.txt").write_text(NOTICE, encoding="utf-8", newline="\n")
    with zipfile.ZipFile(place / "checker.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for path in [*sorted((HERE / "checker").glob("*.py")), *sorted((HERE / "data").iterdir())]:
            archive.writestr(zipfile.ZipInfo(path.relative_to(HERE).as_posix()), path.read_bytes(), zipfile.ZIP_DEFLATED)
        archive.writestr(zipfile.ZipInfo("answer.py"), (HERE / "page/answer.py").read_bytes(), zipfile.ZIP_DEFLATED)
    (place / "game.json").write_text(json.dumps(game()), encoding="utf-8", newline="\n")
    for name in ("index.html", "style.css", "app.js", "worker.js"):
        shutil.copyfile(HERE / "page" / name, place / name)
    (place / ".nojekyll").touch()
    return place


class Server(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map,
                      ".js": "text/javascript", ".mjs": "text/javascript", ".wasm": "application/wasm"}

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, *_):
        pass


def main():
    if set(sys.argv[1:]) - {"--serve"}:
        sys.exit(__doc__)
    place = build()
    size = sum(p.stat().st_size for p in place.rglob("*") if p.is_file())
    print(f"Built {place}, {size / 1e6:.0f} MB")
    if "--serve" in sys.argv:
        print(f"Open http://127.0.0.1:{PORT} and press Ctrl+C here when you are done.", flush=True)
        with http.server.ThreadingHTTPServer(("127.0.0.1", PORT), lambda *a: Server(*a, directory=place)) as server:
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    main()
