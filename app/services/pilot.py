"""A fixed retrieval pool. Hide ranks, predictions and other ratings during independent review."""
import hashlib
import json
import random
from collections import Counter, defaultdict

from app.services import catalogue

LABELS = {
    "passage": ("relevant", "irrelevant", "uncertain"),
    "benchmark": ("relevant", "irrelevant", "uncertain"),
    "citation": ("supported", "partial", "contradicted", "unsupported", "uncertain"),
    "site": ("site", "background", "affiliation", "review", "external_dataset", "uncertain"),
}


def token(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()[:24]


def load():
    rows = catalogue.checked_manifest()
    raw = (catalogue.ROOT / "pilot.json").read_bytes()
    packet = hashlib.sha256(raw).hexdigest()
    data = json.loads(raw)
    if data["snapshot"] != catalogue.snapshot_id(rows):
        raise ValueError("Stale evaluation")
    return packet, rows, data, cases(data, rows)


def cases(data, rows):
    pool = {}

    def add(track, prompt, ref, qid="", prediction=None):
        key = token([track, prompt, ref, qid])
        paper = ref[0]
        pool[key] = {"id": key, "track": track, "prompt": prompt, "ref": ref,
                     "domain": qid.split("-")[0] if qid else rows[paper]["domain"],
                     "first_case": paper in data["nigeria"] or qid == "neonatal-01",
                     "prediction": prediction}
        return key

    for name, arm in data["retrieval"].items():
        for method in ("keyword", "hybrid"):
            arm[method + "_cases"] = [add("benchmark", arm["query"], ref, name) for ref in arm[method]]
    for query, ref in data["legacy"]:
        add("passage", query, ref)
    for claim, ref in data["claims"]:
        add("citation", claim, ref)
    for item in data["sites"]:
        add("site", item["country"], [item["paper"]], prediction=item["prediction"])
    return dict(sorted(pool.items(), key=lambda kv: (not kv[1]["first_case"], kv[0])))


def votes(db, project, packet):
    result = defaultdict(list)
    for row in db.execute("""SELECT actor,case_id,payload FROM pilot_reviews
            WHERE project_id=? AND packet=? ORDER BY position_no""", (project, packet)):
        result[row["case_id"]].append({"actor": row["actor"], **json.loads(row["payload"])})
    return result


def state(entries):
    if len(entries) < 2:
        return "pending", None
    if len(entries) == 3:
        label = entries[2]["label"]
        return ("unresolved", None) if label == "uncertain" or entries[2].get("scope") == "uncertain" else ("adjudicated", label)
    if (entries[0]["label"] == entries[1]["label"] != "uncertain"
            and entries[0].get("scope") == entries[1].get("scope") != "uncertain"):
        return "agreed", entries[0]["label"]
    return "disputed", None


def paired_precision(keyword, hybrid):
    differences = [h - k for k, h in zip(keyword, hybrid, strict=True)]
    n = len(differences)
    result = {"questions": n, "hybrid_minus_keyword": None, "interval_95": None}
    if n:
        result["hybrid_minus_keyword"] = round(sum(differences) / (5 * n), 4)
    if n >= 2:
        rng = random.Random(11)  # noqa: S311 - reproducible bootstrap resampling
        samples = sorted(sum(rng.choices(differences, k=n)) for _ in range(2000))
        result["interval_95"] = [round(samples[i] / (5 * n), 4) for i in (49, 1949)]
    return result


def metrics(pool, reviews, data):
    final = {}
    by_track = {name: Counter() for name in LABELS}
    matrix = Counter()
    for key, case in pool.items():
        status, label = state(reviews.get(key, []))
        by_track[case["track"]][status] += 1
        if label:
            final[key] = label
            if case["track"] == "site":
                classification = "true_" if (label == "site") == case["prediction"] else "false_"
                matrix[classification + ("positive" if case["prediction"] else "negative")] += 1

    def ratio(value, n):
        return round(value / n, 4) if n else None

    scores = {}
    comparison = {}
    for method in ("keyword", "hybrid"):
        scored = []
        controls = []
        domains = defaultdict(list)
        for qid, arm in data["retrieval"].items():
            keys = arm[method + "_cases"]
            # Matched denominator for both systems. Missing ranks count as nonrelevant.
            both = arm["keyword_cases"] + arm["hybrid_cases"]
            if both and all(key in final for key in both):
                relevant = sum(final[key] == "relevant" for key in keys)
                if qid.endswith(("-19", "-20")):
                    controls.append(relevant)
                else:
                    scored.append(relevant)
                    domains[qid.split("-")[0]].append(relevant)
        scores[method] = scored
        comparison[method] = {"questions": len(scored), "precision_at_5": ratio(sum(scored), 5 * len(scored)),
                              "controls_scored": len(controls), "controls_with_positive": sum(bool(n) for n in controls),
                              "domains": {d: {"questions": len(nums), "precision_at_5": ratio(sum(nums), 5 * len(nums)),
                                              "success_at_5": ratio(sum(bool(n) for n in nums), len(nums))}
                                          for d, nums in domains.items()},
                              "success_at_5": ratio(sum(bool(n) for n in scored), len(scored))}
    tp = matrix["true_positive"]
    agreement = {}
    for track in LABELS:
        pairs = [reviews[k][:2] for k, case in pool.items()
                 if case["track"] == track and len(reviews.get(k, [])) >= 2]
        agreement[track] = {"pairs": len(pairs),
                            "agreement": ratio(sum(a["label"] == b["label"] for a, b in pairs), len(pairs)),
                            "decisions": Counter(final[k] for k in final if pool[k]["track"] == track)}
    nigeria = Counter()
    for k, case in pool.items():
        if case["track"] == "site" and case["first_case"]:
            nigeria[(reviews[k][-1]["scope"] if final[k] == "site" else "other_location_or_source")
                    if k in final else "pending"] += 1
    return {"paired_precision": paired_precision(**scores),
            "nigeria": nigeria, "tracks": by_track, "agreement": agreement, "comparison": comparison, "site_counts": matrix,
            "site_precision": ratio(tp, tp + matrix["false_positive"]),
            "site_recall": ratio(tp, tp + matrix["false_negative"])}


def evidence(case, row, start=1):
    paper, *anchor = case["ref"]
    if anchor:
        start = anchor[0]
    with catalogue.Catalogue().connection() as db:
        records = db.execute("""SELECT p.ordinal,p.body,p.page,d.metadata,d.chunks FROM passages p
            JOIN papers d ON p.paper=d.id WHERE d.id=? AND d.digest=? AND p.ordinal>=?
            ORDER BY p.ordinal LIMIT ?""", (paper, row["sha256"], start, 1 if anchor else 4)).fetchall()
        contents = [] if anchor else [(r["page"], r["first_chunk"]) for r in db.execute(
            "SELECT page,MIN(ordinal) AS first_chunk FROM passages WHERE paper=? GROUP BY page ORDER BY page", (paper,))]
    if not records or records[0]["ordinal"] != start:
        raise ValueError("Missing citation")
    if anchor and hashlib.sha256(records[0]["body"].encode()).hexdigest() != anchor[1]:
        raise ValueError("Changed passage")
    meta = json.loads(records[0]["metadata"])
    return {"paper": {k: row[k] for k in ("id", "title", "doi", "url", "sha256", "year")}, "rights": meta["rights"], "chunks": records[0]["chunks"],
            "contents": [{"section": meta["sections"][page - 1], "start": n} for page, n in contents],
            "passages": [{"chunk": r["ordinal"], "section": meta["sections"][r["page"] - 1],
                          "text": r["body"]} for r in records]}
