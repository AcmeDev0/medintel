"""Publish reproducible supplement receipts and non-verbatim body terms only."""

import argparse
import json
import math
import re
import sqlite3
from collections import Counter
from contextlib import closing

from scripts.health_fulltext import BASE, ROOT

TOKEN = re.compile(r"\b[a-z]{5,24}\b")
STOP = set(
    "these other studies results their those study table which where methods participants using however group groups treatment research during based patients analysis figure compared disease health after among before between clinical patient first while reported following higher different significant similar within observed effect effects included found possible associated values primary number outcome outcomes intervention model models control hospital shown supplementary sample information characteristics baseline confidence significantly approach available author although changes lower design review assessed evaluation cases article participants healthcare including there participants total across respectively previous without data obtained important healthcare average increased levels population additional relevant current identified significant present systematic studies method values median conducted".split()
)


def terms(db):
    """Two-pass document frequencies over nonabstract body sections."""
    df = Counter()
    counts = Counter()
    top = {}

    def finish(key, freq):
        if not freq:
            raise ValueError("Missing body")
        df.update(freq.keys())
        top[key] = freq.most_common(120)

    previous = None
    freq = Counter()
    for key, label, body in db.execute("SELECT paper,section,body FROM passages ORDER BY rowid"):
        counts[key] += 1
        if previous != key:
            if previous:
                finish(previous, freq)
                if key in top:
                    raise ValueError("Non-contiguous record")
            previous = key
            freq = Counter()
        if label != "Abstract":
            freq.update(t for t in TOKEN.findall(body.lower()) if t not in STOP)
    if previous:
        finish(previous, freq)
    for key, items in top.items():
        scores = {
            word: (1 + math.log(n)) * math.log(len(top) / df[word])
            for word, n in items
            if df[word] >= 3 and n >= 2
        }
        yield key, [counts[key], " ".join(sorted(scores, key=lambda t: (-scores[t], t))[:12])]


def publish(db, expected):
    db.execute("BEGIN")
    rows = {r[0]: json.loads(r[1]) for r in db.execute("SELECT id,meta FROM docs ORDER BY id")}
    sources = json.loads((BASE / "beta/health.json").read_text(encoding="utf8"))
    candidates = {r[0]: r for r in sources}
    if len(rows) != expected:
        raise ValueError("Full-text collection incomplete")
    for key, r in rows.items():
        if candidates[key][5:7] != [r["doi"], r["pmid"]] or not r["license"]:
            raise ValueError("Identity or licence mismatch")
    body = dict(terms(db))
    if body.keys() != rows.keys():
        raise ValueError("Incomplete index")
    manifest = BASE / "corpus/phase15.jsonl"
    # Public receipts contain only identifiers, licence, retrieval date and content digest.
    receipts = [{k: r[k] for k in ("id", "sha256", "license", "retrieved")} for r in rows.values()]
    manifest.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in receipts),
        encoding="utf8",
        newline="\n",
    )
    (BASE / "beta/body-terms.json").write_text(
        "{" + ",\n".join(json.dumps(k) + ":" + json.dumps(body[k]) for k in rows) + "}\n",
        encoding="utf8",
        newline="\n",
    )
    print(len(rows), "articles,", sum(v[0] for v in body.values()), "sections")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--expected", type=int, default=7200)
    args = p.parse_args()
    with closing(sqlite3.connect((ROOT / "index.sqlite3").as_uri() + "?mode=ro", uri=True)) as db:
        publish(db, args.expected)
