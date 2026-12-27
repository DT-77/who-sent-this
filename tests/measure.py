"""Counts right and wrong answers on the samples, and writes results/results.md."""

import csv
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

from checker import headers, judge  # noqa: E402

ORDER = ["fake", "careful", "unknown", "clear"]
WORDS = {"fake": "Looks fake", "careful": "Be careful", "unknown": "Can't tell", "clear": "Address is real"}
FIRST_SET = 16  # honest-01 to honest-16 and fake-01 to fake-16


def build():
    with open(HERE / "samples" / "list.csv", encoding="utf-8", newline="") as file:
        rows = [r for r in csv.DictReader(file)]
    for row in rows:
        with open(HERE / "samples" / row["file"], "rb") as file:
            row["answer"] = judge.read(headers.load(file), known=["northbank.example"]).answer
        row["second"] = row["kind"] != "broken" and int(row["file"].split("-")[1]) > FIRST_SET

    out = [(HERE / "results" / "about.md").read_text(encoding="utf-8").strip(), "",
           "## All samples, with the finished rules", "",
           "| | " + " | ".join(WORDS[a] for a in ORDER) + " |", "|---|---|---|---|---|"]
    for kind in ("honest", "fake"):
        count = Counter(r["answer"] for r in rows if r["kind"] == kind)
        out.append(f"| {sum(count.values())} {kind} emails | " + " | ".join(str(count[a]) for a in ORDER) + " |")
    for kind, title in (("honest", "Honest emails"), ("fake", "Fake emails"), ("broken", "Broken emails")):
        out += ["", f"### {title}", "", "| Sample | What it is | Answer |", "|---|---|---|"]
        for row in rows:
            if row["kind"] == kind:
                name = row["file"].removesuffix(".eml") + ("*" if row["second"] else "")
                out.append(f"| {name} | {row['what it is']} | {WORDS[row['answer']]} |")
    out += ["", "\\* from the second set.", ""]
    return "\n".join(out)


if __name__ == "__main__":
    text = build()
    (HERE / "results" / "results.md").write_text(text, encoding="utf-8", newline="\n")
    print(text)
