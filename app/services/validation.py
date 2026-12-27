"""Compare saved map predictions with independent assessments of the sampled papers."""
from collections import Counter, defaultdict


def candidates(plan):
    return [r["id"] for r in plan["records"] if not r["registration"] and not r["excluded"]]


def evaluate(plan, events):
    votes = defaultdict(dict)
    for entry in events:
        if entry["action"] != "coverage_assessment" or entry["actor"] == plan["creator"]:
            continue
        data = entry["after"]
        if data["item_id"] == plan["item_id"]:
            votes[data["cell_id"]][entry["actor"]] = data["labels"]
    papers = candidates(plan)
    totals = Counter()
    cells = []
    for cell in plan["opportunities"]:
        reviews = votes[cell["id"]]
        counts = Counter()
        errors = []
        for paper in papers:
            labels = [review[paper] for review in reviews.values()]
            if len(labels) < 2:
                category = "pending"
            elif len(set(labels)) > 1:
                category = "disagreement"
            elif labels[0] == "uncertain":
                category = "uncertain"
            else:
                predicted = paper in cell["papers"]
                actual = labels[0] == "include"
                category = ("true_" if actual == predicted else "false_") + ("positive" if predicted else "negative")
            counts[category] += 1
            if category in {"false_positive", "false_negative", "disagreement"}:
                errors.append({"paper": paper, "category": category})
        totals.update(counts)
        cells.append({"id": cell["id"], "reviewers": sorted(reviews), "counts": dict(counts), "errors": errors})
    tp = totals["true_positive"]
    predicted = tp + totals["false_positive"]
    relevant = tp + totals["false_negative"]
    scored = predicted + totals["true_negative"] + totals["false_negative"]
    return {"cells": cells, "counts": dict(totals), "scored": scored, "possible": len(cells) * len(papers),
            "precision": tp / predicted if predicted else None, "recall": tp / relevant if relevant else None}


def benchmark(events):
    return {e["after"]["item_id"]: evaluate(e["after"], events)
            for e in events if e["action"] == "research_plan"}
