"""Gets new versions of the two large lists in data/. Run it once or twice a year.

    python update_lists.py            shows what would change
    python update_lists.py --write    changes the files

Anyone can edit Wikidata, so a company whose website changed keeps the old one, and is
shown to you. Check it, and use --accept NAME if the new one is right.
"""

import argparse
import datetime
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from checker import domains

AGENT = {"User-Agent": "list-updater/1.0"}
SUFFIXES = "https://publicsuffix.org/list/public_suffix_list.dat"
WIKIDATA = "https://query.wikidata.org/sparql?"
MAX_ANSWER = 60 * 1024 * 1024
# A new name needs this many languages in Wikipedia. With all 18,000 names, bing.com looked like a fake.
FAMOUS = 20
# Kinds of companies, and in how many languages Wikipedia must write about one.
KINDS = [("Q22687 Q837171 Q848507 Q806718 Q11691 Q1416431", 15), ("Q986008 Q1132245 Q4182287 Q17075221 Q66662033", 8),
         ("Q4382945 Q507619 Q216107 Q180846 Q18043413 Q41171672", 15), ("Q2401749 Q1941618 Q11371 Q1058914", 15),
         ("Q1529128 Q17377208 Q2990216 Q3917681", 8), ("Q35127 Q3220391 Q202833 Q865493 Q193424 Q1668024 Q7397", 40),
         ("Q891723 Q6881511", 30), ("Q4830453 Q783794 Q431289 Q167270", 30), ("Q46970", 30), ("Q2143354 Q6500733", 10),
         ("Q210167 Q1137655 Q18127 Q2085381 Q1631129", 25), ("Q786820 Q3477363 Q1589009", 30),
         ("Q25401607 Q13479982 Q1137109", 5), ("Q59152282 Q220499 Q122759350 Q63241860", 10)]
COUNTRIES = ("Q30 Q145 Q183 Q142 Q55 Q31 Q38 Q29 Q45 Q155 Q96 Q16 Q408 Q334 Q833 Q668 Q17 Q39 Q40 Q34 Q20 Q35 Q33 Q36 "
             "Q213 Q27 Q258 Q8646 Q148 Q884 Q252 Q928 Q869 Q43 Q414 Q664").split()
BY_KIND = """SELECT ?i ?l ?w ?n WHERE { VALUES ?c { %s } ?i wdt:P31 ?c; wdt:P856 ?w; wikibase:sitelinks ?n. FILTER(?n>=%d)
 FILTER NOT EXISTS { ?i wdt:P576 ?e } ?i rdfs:label ?l. FILTER(LANG(?l) IN ("en","mul")) }"""
# Wikidata also gives a legal form to towns and regions, which aren't companies.
TOWNS = ("Q29585954 Q99691499 Q15284 Q127448 Q5153359 Q38911 Q117351898 Q5328061 Q27116296 Q112127794 Q112128745 "
         "Q2177636 Q62326 Q856076").split()
BY_COUNTRY = """SELECT DISTINCT ?i ?l ?w ?n WHERE { ?i wdt:P17 wd:%s; wdt:%s ?x; wdt:P856 ?w; wikibase:sitelinks ?n.
 FILTER(?n>=%d) FILTER NOT EXISTS { ?i wdt:P576 ?e } FILTER(?x NOT IN (%s)) ?i rdfs:label ?l. FILTER(LANG(?l)="en") }"""
# Websites that belong to somebody else than the company that is written about.
SHARED = set("facebook.com google.com wordpress.com instagram.com twitter.com linkedin.com archive.org vk.com youtube.com "
             "x.com microsoft.com apple.com bing.com amazon.com yahoo.com wikimedia.org github.com live.com".split())
FORMS = set("inc corporation corp company co holdings holding ltd limited plc ag sa se nv spa gmbh ab asa as oyj llc kg".split())


def get(address, seconds=70):
    with urllib.request.urlopen(urllib.request.Request(address, headers=AGENT), timeout=seconds) as answer:
        data = answer.read(MAX_ANSWER + 1)
    if len(data) > MAX_ANSWER:
        raise ValueError("the answer is too large")
    return data


def ask(question):
    for wait in (5, 20, 0):
        try:
            rows = json.loads(get(WIKIDATA + urllib.parse.urlencode({"query": question, "format": "json"})))["results"]["bindings"]
            return [(row["l"]["value"], row["w"]["value"], int(row["n"]["value"])) for row in rows]
        except (OSError, ValueError, KeyError):
            time.sleep(wait)
    return None


def plain(text):
    return re.sub(r"['’`]", "", domains.without_accents(text)).lower()


def companies(rows):
    """The name in one word -> its websites, the best one first. If two companies share a name, the
    more famous one wins. If one company has many websites, the one that ends with .com wins."""
    known = {domains.readable(domains.owner(name)).split(".")[0] for name in domains.known_names()}
    shared, best = SHARED | domains.shared_endings(), {}
    for name, site, fame in rows:
        try:
            host = (urllib.parse.urlsplit(site).hostname or "").lower()
        except ValueError:
            continue
        site = domains.owner(host)
        if not re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+", site) or re.fullmatch(r"Q\d+", name) or site in shared \
                or re.search(r"\.(gov|edu|gob|ac|go|lg)(\.|$)", "." + site):
            continue
        words = re.findall(r"[^\W_]+", plain(re.sub(r"\(.*?\)", "", name)))
        while words and words[-1] in domains.AROUND | FORMS:
            words.pop()
        while words and words[0] in domains.AROUND:
            words.pop(0)
        label = re.sub("[^a-z0-9]", "", site.split(".")[0])
        for word in {"".join(words), label if len(label) > 4 and label in re.sub("[^a-z0-9]", "", plain(name)) else ""}:
            if len(word) > 3 and word.isascii() and not word.isdigit() and word not in known:
                if fame > best.get(word, (0,))[0]:
                    best[word] = (fame, set())
                if fame == best[word][0]:
                    best[word][1].add(site)
    return {word: sorted(sites, key=lambda s: (not s.endswith(".com"), len(s), s)) for word, (_, sites) in best.items()}


def choose(old, rows):
    """The companies that are in the old list or famous."""
    famous = companies([row for row in rows if row[2] >= FAMOUS])
    return {name: sites for name, sites in companies(rows).items() if name in old or name in famous}


def merge(old, new, accept=()):
    """Returns the list to write, and the names whose website changed."""
    changed = {name: (old[name], sites[0]) for name, sites in new.items() if name in old and old[name] not in sites}
    out = {name: old[name] if name in old and name not in accept else sites[0] for name, sites in new.items()}
    return out, changed


def check_suffixes(data):
    """Says what is wrong with a new Public Suffix List, or returns nothing."""
    try:
        lines = {line.strip() for line in data.decode("utf-8").splitlines()}
    except UnicodeDecodeError:
        return "it isn't text"
    if not {"com", "co.uk", "com.sg", "github.io", "// ===BEGIN PRIVATE DOMAINS==="} <= lines:
        return "well-known endings are missing"
    old = sum(1 for _ in domains._lines("public_suffix_list.dat"))
    new = sum(1 for line in lines if line and not line.startswith("//"))
    return "" if 0.9 * old < new < 1.5 * old else f"it has {new} endings, and the old one has {old}"


def main():
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("--write", action="store_true", help="change the files")
    options.add_argument("--accept", metavar="NAME", action="append", default=[], help="take the new website of this company")
    args = options.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    try:
        suffixes = get(SUFFIXES).replace(b"\r\n", b"\n")
        problem = check_suffixes(suffixes)
    except OSError as error:
        suffixes, problem = b"", str(error)
    print(f"Public Suffix List: {'not used, because ' + problem if problem else 'fine'}")

    questions = [BY_KIND % (" ".join("wd:" + kind for kind in kinds.split()), fame) for kinds, fame in KINDS]
    towns = ", ".join("wd:" + town for town in TOWNS)
    questions += [BY_COUNTRY % (country, field, 12 if country == "Q30" else 6, towns)
                  for country in COUNTRIES for field in ("P452", "P1454")]
    with ThreadPoolExecutor(4) as pool:
        answers = list(pool.map(ask, questions))
    missing = sum(answer is None for answer in answers)
    old = dict(line.split() for line in domains._lines("company-names.txt"))
    new, changed = merge(old, choose(old, [row for answer in answers for row in answer or ()]), args.accept)
    gone, added = old.keys() - new.keys(), new.keys() - old.keys()
    print(f"Companies: {len(old)} before, {len(new)} now, {len(added)} new, {len(gone)} gone, {len(changed)} with another website")
    for name, (before, after) in sorted(changed.items()):
        print(f"  {name}: {before} -> {after}" + (" (taken)" if name in args.accept else " (kept the old one)"))
    fine = not missing and len(gone) < 0.1 * len(old)
    if not fine:
        print(f"Not used: {missing} of {len(questions)} questions had no answer, and {len(gone)} companies would be gone.")

    if args.write:
        if not problem:
            (domains.DATA / "public_suffix_list.dat").write_bytes(suffixes)
        if fine:
            today = datetime.date.today()
            (domains.DATA / "company-names.txt").write_text(
                "# Large companies and their websites, for senders that show nothing but a company's name.\n"
                f"# From Wikidata, {today.day} {today:%B %Y}, which gives its data away under CC0. The names that are\n"
                "# copied most often are in known-names.txt, where the rules are stricter.\n"
                + "".join(f"{name} {site}\n" for name, site in sorted(new.items())), encoding="utf-8", newline="\n")
        print("Now run the tests:  python -m unittest")


if __name__ == "__main__":
    main()
