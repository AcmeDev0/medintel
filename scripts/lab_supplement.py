"""Build public discovery terms and private import batches for the frozen update."""

import json
import math
import re
import sqlite3
from collections import Counter

from scripts.lab_extend import BASE, FROZEN, ROOT
from scripts.lab_import import prepare


def main():
    rows = list(map(json.loads, FROZEN.read_text(encoding="utf8").splitlines()))
    regional = FROZEN.name == "phase11.jsonl"
    prepare(extension=True, regional=regional)
    db = sqlite3.connect((ROOT / "index.sqlite3").as_uri() + "?mode=ro", uri=True)
    counts = {p["id"]: Counter() for p in rows}
    passages = 0
    for key, text in db.execute("select paper,body from passages"):
        counts[key].update(re.findall(r"\b[a-z]{4,28}\b", text.lower()))
        passages += 1
    doc_count = Counter(t for counter in counts.values() for t in counter)
    focus = set(
        "nigeria nigerian phototherapy bilirubin jaundice neonatal newborn africa african malaria ghana kenya uganda ethiopia tanzania rwanda zambia senegal cameroon".split()
    )
    result = []
    for row in rows:
        words = counts[row["id"]]
        if not words:
            raise ValueError("Empty paper")

        def score(word, words=words):
            return -(1 + math.log(words[word])) * math.log((len(rows) + 1) / doc_count[word]), word

        selected = sorted(
            (w for w, n in words.items() if n >= 3 and doc_count[w] <= 150), key=score
        )[:40]
        public = {
            key: row[key]
            for key in (
                "id",
                "title",
                "doi",
                "journal",
                "year",
                "domain",
                "regional_query",
                "pmid",
                "license",
            )
        }
        public["terms"] = " ".join(sorted(set(selected) | (focus & words.keys())))
        result.append(public)
    (BASE / ("beta/regional.json" if regional else "beta/supplement.json")).write_text(
        json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf8"
    )
    print(passages, "passages", sum(p["regional_query"] for p in rows), "regional records")


if __name__ == "__main__":
    main()
