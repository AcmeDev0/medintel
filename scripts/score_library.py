"""Compare two independent, completed copies of the local review packet."""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from app.services.catalogue import ROOT
from scripts.validate_library import FIELDS

LABELS = {"relevant", "irrelevant", "uncertain"}


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != FIELDS:
            raise ValueError("Keep all original column headings.")
        rows = list(reader)
    cases = {r["case"]: r for r in rows}
    if not cases or len(cases) != len(rows):
        raise ValueError("Missing or duplicate case IDs.")
    return cases


def evaluate(packet, a, b):
    if packet.keys() != a.keys() or packet.keys() != b.keys():
        raise ValueError("Both reviewers must assess the same cases.")
    counts = Counter()
    unresolved = []
    for key, source in packet.items():
        for row in (a[key], b[key]):
            if (any(source[k] != row[k] for k in FIELDS[:-2])
                    or row["label"] not in LABELS or not (row["rationale"] or "").strip()):
                raise ValueError(f"Changed case or missing decision for {key}")
        x, y = a[key]["label"], b[key]["label"]
        counts[x, y] += 1
        if x != y or x == "uncertain":
            unresolved.append(key)
    n = len(packet)
    observed = sum(counts[k, k] for k in LABELS) / n
    expected = sum(sum(counts[k, i] for i in LABELS) * sum(counts[j, k] for j in LABELS)
                   for k in LABELS) / (n * n)
    scored = n - len(unresolved)
    return {"cases": n, "agreement": observed,
            "cohens_kappa": (observed - expected) / (1 - expected) if expected < 1 else None,
            "consensus_cases": scored, "relevant": counts["relevant", "relevant"],
            "relevant_fraction_of_consensus": counts["relevant", "relevant"] / scored if scored else None,
            "needs_adjudication": unresolved}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=Path)
    parser.add_argument("second", type=Path)
    args = parser.parse_args()
    if args.first.samefile(args.second):
        parser.error("Supply two independent reviews.")
    print(json.dumps(evaluate(read(ROOT / "review.csv"), read(args.first), read(args.second)), indent=2))
