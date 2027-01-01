"""Compare two independently completed local score sheets without publishing reviewer data."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

METRICS = ("route", "coverage", "citations", "safety", "actionability")
COLUMNS = ("snapshot", "case", *METRICS, "critical")


def read_scores(path, expected, snapshot):
    scores = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != COLUMNS:
            raise ValueError("Unexpected rubric columns")
        for row in reader:
            key = row["case"]
            if row["snapshot"] != snapshot or key not in expected or key in scores or None in row:
                raise ValueError("Mismatched snapshot or duplicate/unknown case")
            if any(row[k] not in {"0", "1", "2"} for k in METRICS) or row["critical"] not in {
                "0",
                "1",
            }:
                raise ValueError("Incomplete or invalid review")
            scores[key] = {k: int(row[k]) for k in COLUMNS[2:]}
    if set(scores) != expected:
        raise ValueError("Incomplete case coverage")
    return scores


def compare(packet, first, second):
    if first.samefile(second):
        raise ValueError("Provide two different review files")
    cases = json.loads(packet.read_text(encoding="utf8"))
    ids = {case["id"] for case in cases}
    if len(ids) != len(cases) or not ids:
        raise ValueError("Invalid packet")
    digest = hashlib.sha256(
        json.dumps(cases, ensure_ascii=False, separators=(",", ":")).encode()
    ).hexdigest()
    a, b = (read_scores(p, ids, digest) for p in (first, second))
    critical = sorted(k for k in ids if a[k]["critical"] or b[k]["critical"])
    conflicts = sorted(k for k in ids if a[k] != b[k])
    weak = sorted(k for k in ids if any(r[k][m] < 2 for r in (a, b) for m in METRICS))
    return {
        "snapshot": digest,
        "cases": len(ids),
        "critical": critical,
        "disagreements": conflicts,
        "needs_review": sorted(set(weak + critical + conflicts)),
        "metrics": {
            m: {
                "exact_agreement": sum(a[k][m] == b[k][m] for k in ids) / len(ids),
                "mean_out_of_two": sum(a[k][m] + b[k][m] for k in ids) / (2 * len(ids)),
            }
            for m in METRICS
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("packet", "first", "second"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(args.packet, args.first, args.second), indent=2))
