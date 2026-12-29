"""Publish only unverified register metadata, never document content or private judgements."""

import csv
import json
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]


def main():
    pilot = json.loads((ROOT / "app/pilot.json").read_text(encoding="utf8"))
    result = []
    with (ROOT / "corpus/manifest.csv").open(encoding="utf8") as f:
        for row in csv.DictReader(f):
            ref = pilot.get(row["doc_id"])
            if ref and ref["sha256"] != row["sha256"]:
                raise ValueError("Pilot version changed")
            uri = urlsplit(row["url"])
            if uri.scheme != "https" or not uri.hostname:
                raise ValueError("Bad source link")
            record = {
                k: row[k]
                for k in [
                    "doc_id",
                    "title",
                    "authority",
                    "jurisdiction",
                    "url",
                    "topics",
                    "retrieved_at",
                    "sha256",
                ]
            }
            record["flag"] = (
                "Draft"
                if "draft" in row["reported_status"] or "draft" in row["title"].lower()
                else "Unverified"
            )
            if ref:
                record["pilot"] = {
                    k: ref[k] for k in ["number", "question", "pages", "lead", "second", "hold"]
                }
                if ref["hold"]:
                    record["flag"] = "On hold"
            result.append(record)
    result.sort(
        key=lambda r: (r.get("pilot", {}).get("number", 999), r["jurisdiction"], r["authority"])
    )
    assert len(result) == 146 and len([r for r in result if r.get("pilot")]) == 17
    (ROOT / "beta/register.json").write_text(
        json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main()
