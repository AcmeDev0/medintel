"""Build public search terms from the local catalogue, never exporting passages."""
import json
import math
import re
import sqlite3
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def build():
    expected = {row["id"]: row["sha256"] for phase in ("phase8", "phase9")
                for row in map(json.loads, (ROOT / f"corpus/{phase}.jsonl").read_text(encoding="utf8").splitlines())}
    frequencies = {}
    totals = Counter()
    path = ROOT / "data/africa-library/index.sqlite3"
    with sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True) as db:
        for key, meta in db.execute("SELECT id, metadata FROM papers ORDER BY id"):
            if expected.get(key) != json.loads(meta)["sha256"]:
                raise ValueError("Catalogue and manifest differ")
            frequencies[key] = Counter()
        for key, body in db.execute("SELECT paper, body FROM passages"):
            frequencies[key].update(re.findall(r"\b[a-z]{4,28}\b", body.lower()))
    if frequencies.keys() != expected.keys() or len(expected) != 2500:
        raise ValueError("Incomplete catalogue")
    for counts in frequencies.values():
        totals.update(counts.keys())
    focus = set("nigeria nigerian phototherapy bilirubin jaundice neonatal newborn africa african malaria ghana kenya uganda ethiopia tanzania rwanda zambia senegal cameroon".split())
    result = {}
    for key, counts in frequencies.items():
        def rank(term, counts=counts):
            return (-(1 + math.log(counts[term])) * math.log(2501 / totals[term]), term)
        words = sorted((w for w in counts if 4 <= totals[w] <= 1500 and counts[w] >= 3), key=rank)
        result[key] = " ".join(sorted(set(words[:40]) | (focus & counts.keys())))
    (ROOT / "beta/terms.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf8")


if __name__ == "__main__":
    build()
