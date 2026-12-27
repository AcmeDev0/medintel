"""Bounded, reproducible screening of public bibliographic records."""
import hashlib
import re
from itertools import product

from app.services.literature import LEADS, MARKERS


def identifiers(row):
    yield "id:" + row["id"]
    doi = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", (row.get("doi") or "").strip().lower())
    if doi:
        yield "doi:" + doi
    if row.get("pmcid"):
        yield "pmc:" + row["pmcid"].upper()


def merge(batches):
    """Cluster transitively by identifiers. Preserve exclusion even across conflicting feeds."""
    groups = []
    for source, rows in batches.items():
        for row in rows:
            keys = set(identifiers(row))
            members = [(source, row)]
            for old in groups.copy():
                if old[0] & keys:
                    keys.update(old[0])
                    members.extend(old[1])
                    groups.remove(old)
            groups.append((keys, members))
    for _, members in groups:
        best = max((r for _, r in members), key=lambda r: len(r["abstract"]))
        excluded = any(r["excluded"] for _, r in members)
        yield {**best, "excluded": excluded, "abstract": "" if excluded else best["abstract"],
               "sources": [{"library": s, "id": r["id"], "url": r["url"]} for s, r in members]}


def matches(text, group):
    return any(re.search(r"(?<!\w)" + re.escape(term.strip()) + r"(?!\w)", text, re.I)
               for term in group.split("|"))


def screen(row, request):
    abstract = row.pop("abstract")
    text = " ".join((row["title"] + " " + abstract).split()) if not row["excluded"] else ""
    countries = row.get("countries", [])
    site_matches = [s for s in request.settings if any(matches(country, s) for country in countries)]
    row.update(country_matches=site_matches,
               settings=[s for s in request.settings if s in site_matches or matches(text, s)],
               populations=[p for p in request.populations if matches(text, p)],
               outcome=matches(text, request.outcome), registration=row["id"].startswith("NCT"),
               abstract_hash=hashlib.sha256(abstract.encode()).hexdigest() if abstract else "")
    row["signal"] = next((sentence for sentence in re.split(r"(?<=[.!?])\s+", " ".join(abstract.split()))
                          if 12 <= len(sentence) <= 450 and any(MARKERS[k].search(sentence) for k in LEADS)), "")
    return row


def label(group):
    return group.split("|")[0].strip()


def opportunity(request, setting, population, records, partial, index):
    hits = [r for r in records if setting in r["settings"] and population in r["populations"]]
    papers = [r for r in hits if not r["registration"]]
    trials = [r["id"] for r in hits if r["registration"]]
    aligned = [r["id"] for r in papers if r["outcome"]]
    signals = [r["id"] for r in papers if r["signal"]]
    # Only rank leads with some bibliographic support. Missing text earns no points.
    points = {"limitation or future work": 2 * min(len(signals), 2),
              "outcome mentioned": min(len(aligned), 2),
              "registration overlap": -int(bool(trials))}
    score = max(0, sum(points.values())) if papers and not partial else None
    group = f"{label(population)} in {label(setting)}"
    outcome = label(request.outcome)
    if partial or not papers:
        stage = "Expand search"
    elif signals:
        stage = "Check reported limitations"
    elif not aligned:
        stage = "Verify outcome coverage"
    else:
        stage = "Review existing evidence"
    return {
        "id": f"cell-{index}", "setting": setting, "population": population,
        "papers": [r["id"] for r in papers], "trials": trials, "aligned": aligned, "signals": signals,
        "score": score, "points": points, "stage": stage,
        "question": f"What does the evidence on {request.keywords} show about {outcome} among {group}?",
        "objective": f"Map how studies of {request.keywords} define and measure {outcome} among {group}.",
        "method": ("Start with a scoping review. Search regional collections and vary population and setting terms."
                   if partial or not aligned else
                   "Compare full texts by design, outcome definition, follow-up and risk of bias. Check for overlapping cohorts."),
        "next_steps": [
            f"Screen studies of {group}. Record exclusions and check actual recruitment sites.",
            ("Trace registry IDs to results and compare ongoing protocols before proposing new work."
             if trials else "Search trial registries with location and eligibility filters."),
            ("Check whether later studies address each flagged limitation." if signals else
             "Obtain missing abstracts and full texts before interpreting coverage."),
            f"Agree on a definition and time point for {outcome}. Assess data access, resources and ethics with local partners.",
        ],
    }


def build(request, batches, coverage):
    records = [screen(row, request) for row in merge(batches)]
    partial = getattr(request, "sample_only", False) or any(c["error"] for c in coverage)
    cells = [opportunity(request, s, p, records, partial, i)
             for i, (s, p) in enumerate(product(request.settings, request.populations), 1)]
    cells.sort(key=lambda c: -(c["score"] if c["score"] is not None else -1))
    return {"method": "MedIntel research planning v1", "criteria": request.model_dump(exclude={"project_id"}),
            "coverage": coverage, "partial": partial, "records": records, "opportunities": cells,
            "duplicates": sum(map(len, batches.values())) - len(records),
            "caution": "Mentions in titles and available abstracts may refer to background, not study sites or eligibility. "
                       "Registration screening uses titles and reported site countries. Sparse matches do not demonstrate novelty. "
                       "Verify relevance, synonyms, overlapping cohorts and later studies before proposing research."}
