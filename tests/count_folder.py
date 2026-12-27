"""Counts the answers for a folder of emails. It prints numbers only, nothing from the emails.

python tests/count_folder.py FOLDER [--trust YOUR-MAIL-SERVICE] [--online]
"""

import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.dont_write_bytecode = True

from checker import headers, judge  # noqa: E402

options = argparse.ArgumentParser()
options.add_argument("folder", type=Path)
options.add_argument("--trust", action="append", default=[])
options.add_argument("--online", action="store_true")
args = options.parse_args()
if args.online:
    from checker.online import Online

count = Counter()
for path in args.folder.iterdir():
    if path.is_file():
        try:
            with open(path, "rb") as file:
                count[judge.read(headers.load(file), trusted=args.trust,
                                 online=Online() if args.online else None).headline] += 1
        except headers.NotAnEmail:
            count["(not an email)"] += 1
for answer, number in count.most_common():
    print(f"{number:6}  {100 * number / count.total():5.1f}%  {answer}")
