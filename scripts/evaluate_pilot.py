"""Freeze the local evaluation pool. Only aggregate retrieval diagnostics go to Git."""
import hashlib
import json
import re
from collections import Counter

from app.config import BASE_DIR
from app.services import catalogue, regions
from scripts.validate_library import QUESTIONS

# Relevance and geographic truth are deliberately not assigned here.
CLAIMS = {
    "PMC12193846": (23, "The readiness assessment includes phototherapy in jaundice management."),
    "PMC11035125": (9, "The participating centres admitted newborns for jaundice and phototherapy."),
    "PMC8895087": (8, "The described unit had phototherapy equipment."),
    "PMC7347129": (6, "The authors list phototherapy among the care requirements discussed."),
    "PMC8893663": (9, "The investigators refer to earlier work in southwest Nigeria in their methods."),
}


def bank():
    questions = {}
    counts = Counter()
    for line in (BASE_DIR / "corpus/pilot-questions.txt").read_text(encoding="utf8").splitlines():
        if line.startswith("["):
            domain = line[1:-1]
        elif line:
            counts[domain] += 1
            questions[f"{domain}-{counts[domain]:02}"] = line
    if counts != dict.fromkeys(catalogue.LABELS, 20) or len(set(questions.values())) != 100:
        raise ValueError("Expected 20 distinct questions per domain")
    return questions


def reference(db, key, chunk):
    row = db.execute("SELECT body FROM passages WHERE paper=? AND ordinal=?", (key, chunk)).fetchone()
    return [key, chunk, hashlib.sha256(row[0].encode()).hexdigest()]


def lexical(db, query):
    stop = set("what how are was the and that from which did who does when for with have this been about".split())
    words = [w for w in re.findall(r"[^\W_]+", query.lower()) if len(w) > 2 and w not in stop]
    match = " OR ".join(f'"{w}"' for w in dict.fromkeys(words))
    cursor = db.execute("""SELECT p.paper,p.ordinal FROM terms JOIN passages p ON p.id=terms.rowid
        WHERE terms MATCH ? ORDER BY bm25(terms,0.25,1),p.paper,p.ordinal""", (match,))
    papers = {}
    for key, chunk in cursor:
        if key not in papers:
            papers[key] = reference(db, key, chunk)
        if len(papers) == 5:
            break
    return list(papers.values())


def pairs(rows, signals, seed):
    result = []
    for domain in catalogue.LABELS:
        for flagged in (True, False):
            pool = []
            for key, row in rows.items():
                if row["domain"] != domain:
                    continue
                mentions = signals[key]["countries"]
                if key in seed:
                    country = "Nigeria"
                elif mentions:
                    country = sorted(mentions)[0]
                else:
                    country = sorted(regions.COUNTRIES)[int(row["sha256"][:8], 16) % len(regions.COUNTRIES)]
                if ("methods" in mentions.get(country, [])) == flagged:
                    pool.append((key not in seed, country not in mentions, row["sha256"], key, country))
            if len(pool) < 10:
                raise ValueError(f"Insufficient cases for {domain}")
            for _, _, _, key, country in sorted(pool)[:10]:
                result.append({"paper": key, "country": country, "prediction": flagged})
    return result


def main():
    index = catalogue.Catalogue()
    rows = catalogue.checked_manifest()
    evidence = regions.read_signals(rows)
    ids, _ = index.matching(["phototherapy"])
    nigeria = [k for k in ids if rows[k]["domain"] == "neonatal" and "Nigeria" in evidence[k]["countries"]]
    sites = pairs(rows, evidence, nigeria)
    data = {"snapshot": catalogue.snapshot_id(rows), "sites": sites, "nigeria": nigeria,
            "retrieval": {}, "claims": [], "legacy": []}
    previous = json.loads((BASE_DIR / "docs/phase9-results.json").read_text(encoding="utf8"))
    development = {}
    with index.connection() as db:
        index.begin(db)
        for key, (ordinal, claim) in CLAIMS.items():
            data["claims"].append([claim, reference(db, key, ordinal)])
        for item in previous["known_item_test"]["results"]:
            for key, ordinal in item["top_five"]:
                data["legacy"].append([item["query"], reference(db, key, ordinal)])
        for target, query in QUESTIONS.items():
            papers = [r["id"] for r in index.search(query, limit=5)]
            development[target] = papers.index(target) + 1 if target in papers else None
        print("Development ranks", development, flush=True)
        for qid, query in bank().items():
            data["retrieval"][qid] = {
                "query": query, "keyword": lexical(db, query),
                "hybrid": [reference(db, r["id"], r["chunk"]) for r in index.search(query, limit=5)]}
            if len(data["retrieval"]) % 10 == 0:
                print(qid, flush=True)
    packet = json.dumps(data, sort_keys=True, ensure_ascii=False).encode()
    temp = catalogue.ROOT / "pilot.tmp"
    temp.write_bytes(packet)
    temp.replace(catalogue.ROOT / "pilot.json")
    results = list(data["retrieval"].values())
    report = {"snapshot": data["snapshot"], "packet": hashlib.sha256(packet).hexdigest(),
              "development_ranks": development, "questions": len(results), "sites": len(sites),
              "nigeria_phototherapy": nigeria, "independent_review": "pending",
              "unique_passage_pairs": sum(len({tuple(r) for r in item["keyword"] + item["hybrid"]}) for item in results),
              "five_results": {arm: sum(len(item[arm]) == 5 for item in results) for arm in ("keyword", "hybrid")}}
    (BASE_DIR / "docs/phase10-results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
