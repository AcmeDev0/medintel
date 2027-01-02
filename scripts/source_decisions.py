"""Reconcile nominated source reviewers against private, credential-checked assignments."""

import argparse

from scripts.routing_study import ROOT, read, require, write


def reconcile(opinions, assignments):
    register = {r["doc_id"]: r["sha256"] for r in read(ROOT / "beta/register.json")
                if r["jurisdiction"] == "Nigeria" and r["flag"] == "Unverified"}
    register.update({r["doc_id"]: r["sha256"] for r in read(ROOT / "beta/monitor.json") if r["sha256"]})
    require(set(assignments) <= set(register))
    records = {}
    for row in opinions:
        key = row["source_id"], row["reviewer"]
        require(key not in records, "Duplicate opinion")
        if (register.get(key[0]) == row["digest"] and row["consent_version"] == "ng17-v1"
                and row["independent"] is True and row["decision"] in ("current", "revise", "uncertain", "exclude")
                and row["anchor"].strip() and row["rationale"].strip()):
            records[key] = row["decision"]
    report = {}
    for source in register:
        group = assignments.get(source, [])
        if not group:
            report[source] = "unassigned"
            continue
        require(len(group) == 3 and all(x["verified"] is True for x in group))
        for field in ("account", "person"):
            require(len({x[field].strip() for x in group if x[field].strip()}) == 3,
                    "Require three different verified reviewers")
        first, second, third = [records.get((source, x["account"])) for x in group]
        if not first or not second:
            report[source] = "awaiting independent reviews"
            continue
        outcome = first if first == second and first != "uncertain" else third
        report[source] = {None: "needs adjudication", "uncertain": "hold", "exclude": "hold",
                          "revise": "needs revision", "current": "candidate for manual approval"}[outcome]
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("opinions")
    parser.add_argument("assignments")
    parser.add_argument("report")
    args = parser.parse_args()
    write(args.report, reconcile(read(args.opinions), read(args.assignments)))
