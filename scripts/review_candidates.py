"""Read a coordinator export offline. Print only a candidate for manual review, never deploy."""

import argparse
import json
import re
from pathlib import Path

OPTIONS = {
    "location": {"site", "background", "affiliation", "review", "external_dataset"},
    "scope": {"evaluated", "availability", "incidental"},
    "support": {"supported", "partial", "contradicted", "unsupported"},
}


def candidate(data):
    if data.get("role") != "owner" or len(data.get("papers", [])) != 5:
        raise ValueError("Complete coordinator packet required")
    output = {}
    for row in data["papers"]:
        key = row["id"]
        if key in output or not re.fullmatch(r"PMC[1-9]\d+", key):
            raise ValueError("Invalid or duplicate identifier")
        decisions = row.get("decisions") or []
        votes = {r["seat"]: r["verdict"] for r in decisions}
        if (
            len(votes) != len(decisions)
            or len({r.get("reviewer") for r in decisions}) != len(votes)
            or not all(r.get("reviewer") for r in decisions)
            or not {"A", "B"} <= votes.keys()
        ):
            raise ValueError("Independent reviews required")
        conflict = any(
            votes["A"].get(k) != votes["B"].get(k) or votes["A"].get(k) not in values
            for k, values in OPTIONS.items()
        )
        if row.get("state") != ("Adjudicated" if conflict else "Agreed"):
            raise ValueError("Resolve all disagreements first")
        final = votes.get("C" if conflict else "A", {})
        if any(final.get(k) not in v for k, v in OPTIONS.items()):
            raise ValueError("Unresolved decision")
        output[key] = (
            "caution"
            if final["support"] != "supported"
            else "direct"
            if final["location"] == "site" and final["scope"] == "evaluated"
            else "context"
        )
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packet", type=Path)
    args = parser.parse_args()
    print(json.dumps(candidate(json.loads(args.packet.read_text(encoding="utf8"))), indent=2))
