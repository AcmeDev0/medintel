"""Offline cross-check of public library identifiers, source receipts and body-term coverage."""

import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]


def verify():
    beta = BASE / "beta"
    ids = []
    for phase in ("phase8", "phase9", "phase10i", "phase11"):
        for line in (BASE / "corpus" / (phase + ".jsonl")).read_text(encoding="utf8").splitlines():
            rec = json.loads(line)
            ids.append((rec["id"], rec["doi"].lower(), rec["pmid"]))
    if len(ids) != 2800 or set(json.loads((beta / "pairs.json").read_text())) != {
        r[0] for r in ids
    }:
        raise ValueError("Workspace collection changed")
    for file in ("discovery", "health"):
        rows = json.loads((beta / (file + ".json")).read_text(encoding="utf8"))
        ids.extend((r[0], r[5].lower(), r[6]) for r in rows)
    if len(ids) != 25000 or any(len(set(values)) != len(ids) for values in zip(*ids, strict=True)):
        raise ValueError("Duplicate PMCID, DOI or PMID or unexpected library size")
    manifest = (BASE / "corpus/phase15.jsonl").read_text(encoding="utf8").splitlines()
    docs = list(map(json.loads, manifest))
    terms = json.loads((beta / "body-terms.json").read_text(encoding="utf8"))
    if len(docs) != 7200 or len(terms) != 7200 or len({r["sha256"] for r in docs}) != 7200:
        raise ValueError("Unexpected article or digest count")
    if set(terms) != {r["id"] for r in docs} or not set(terms) <= {r[0] for r in rows}:
        raise ValueError("Unknown or missing article")
    for r in docs:
        count, words = terms[r["id"]]
        if count < 1 or not re.fullmatch(r"[a-z]{5,24}( [a-z]{5,24}){0,11}", words):
            raise ValueError("Invalid section count or term list for " + r["id"])
        if not re.fullmatch("[a-f0-9]{64}", r["sha256"]) or not re.fullmatch(
            r"https?://creativecommons\.org/(licenses/by/[1-4]\.0|publicdomain/zero/1\.0)/?",
            r["license"],
        ):
            raise ValueError("Unknown licence or digest for " + r["id"])
    print(len(ids), "unique records ·", len(terms), "local full texts · 2800 workspace records")


if __name__ == "__main__":
    verify()
