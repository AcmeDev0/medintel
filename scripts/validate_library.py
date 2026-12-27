"""Validate a local research snapshot and prepare an independent relevance pilot."""
import csv
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

import numpy as np
from defusedxml import ElementTree

from app.services import catalogue, pmc
from scripts.collect_library import keys

# Known articles selected by title before running retrieval. Other hits may also be relevant.
QUESTIONS = {
    "PMC11290675": "What prevents families in Uganda from starting kangaroo care before babies stabilise?",
    "PMC10112003": "Skin to skin care alongside light therapy for newborn jaundice",
    "PMC10869685": "Can two mammographic views improve automated breast cancer screening?",
    "PMC11169143": "How does AI assistance affect radiologists reading chest radiographs?",
    "PMC5050383": "How accurately do wrist wearables measure heart rate in hospital patients?",
    "PMC5851543": "Can a stethoscope made using a 3D printer be validated inexpensively?",
    "PMC11892818": "Can changing addresses in patient records flag housing insecurity?",
    "PMC12042231": "What challenges affect electronic record implementation in sub Saharan Africa?",
    "PMC11770989": "How are prenatal visits linked with breastfeeding in African household surveys?",
    "PMC11809890": "Relationship between antenatal contacts and place of birth in Ethiopia",
}
REPORT = Path("docs/phase8-results.json")
FIELDS = ["case", "domain", "query", "pmcid", "url", "section", "passage", "excerpt", "rights", "label", "rationale"]


def verify(index):
    domains = index.summary()
    seen = set()
    years, types = Counter(), Counter()
    total = size = 0
    rows = catalogue.manifest()
    with index.connection() as db:
        index.begin(db)
        if (db.execute("PRAGMA integrity_check").fetchone()[0] != "ok"
                or db.execute("PRAGMA foreign_key_check").fetchone()):
            raise ValueError("Invalid SQLite database")
        for key, record in rows.items():
            identifiers = keys(record) | {"pmid:" + record["pmid"]}
            if identifiers & seen:
                raise ValueError(f"Duplicate record {key}")
            seen.update(identifiers)
            raw = catalogue.verified_xml(rows, key)
            article = ElementTree.fromstring(raw)
            if article.findtext("./front/article-meta/article-id[@pub-id-type='pmid']") != record["pmid"]:
                raise ValueError(f"PMID mismatch {key}")
            years[min(n.findtext("year") for n in article.findall("./front/article-meta/pub-date")
                      if n.findtext("year"))] += 1
            types[article.get("article-type")] += 1
            size += len(raw)
            meta, sections = pmc.parse(raw, key)
            stored = db.execute("SELECT metadata FROM papers WHERE id=?", (key,)).fetchone()[0]
            if json.loads(stored) != {**meta, **record, "allow_ai": False}:
                raise ValueError(f"Unexpected metadata {key}")
            expected = [(page, body) for page, text in sections
                        for body in index.model.split(" ".join(text.split())) if body.strip()]
            actual = db.execute("""SELECT p.page,p.body,p.ordinal,p.vector,t.body AS indexed,t.title
                FROM passages p JOIN terms t ON t.rowid=p.id WHERE paper=? ORDER BY ordinal""", (key,))
            for i, ((page, text), hit) in enumerate(zip(expected, actual, strict=True), 1):
                v = np.frombuffer(hit["vector"], dtype="<f4")
                if (hit["page"] != page or hit["ordinal"] != i or hit["body"] != text
                        or hit["indexed"] != text or hit["title"] != record["title"]
                        or len(v) != 384 or not np.isclose(np.linalg.norm(v), 1)):
                    raise ValueError(f"Passage validation failed {key} {i}")
                total += 1
        if (db.execute("SELECT count(*) FROM passages").fetchone()[0] != total
                or db.execute("SELECT count(*) FROM terms").fetchone()[0] != total):
            raise ValueError("Unexpected row count")
        if total != sum(d["passages"] for d in domains):
            raise ValueError("Passage count mismatch")
    return domains, {"earliest_xml_year": dict(sorted(years.items())), "article_types": dict(types),
                     "xml_bytes": size, "journal_labels": len({r["journal"] for r in rows.values()})}


def safe_cell(value):
    text = str(value)
    return "'" + text if text.lstrip().startswith(("=", "+", "-", "@")) else text


def title_controls(index, rows):
    """A deliberately easy positive control, ten deterministic papers per domain."""
    results = []
    for domain in catalogue.LABELS:
        pool = sorted((r for r in rows.values() if r["domain"] == domain and r["id"] not in QUESTIONS),
                      key=lambda r: r["sha256"])
        for row in pool[:10]:
            query = " ".join(re.findall(r"[^\W_]+", row["title"])[:8])
            hits = index.search(query, limit=5)
            rank = next((i for i, h in enumerate(hits, 1) if h["id"] == row["id"]), None)
            results.append({"domain": domain, "target": row["id"], "rank_at_5": rank})
    return {"queries": len(results), "first": sum(r["rank_at_5"] == 1 for r in results),
            "top_five": sum(bool(r["rank_at_5"]) for r in results),
            "misses": [r["target"] for r in results if not r["rank_at_5"]]}


def benchmark(index):
    rows = catalogue.manifest()
    results, packet = [], []
    for target, query in QUESTIONS.items():
        hits = index.search(query, limit=5)
        domain = rows[target]["domain"]
        rank = next((n for n, h in enumerate(hits, 1) if h["id"] == target), None)
        results.append({"domain": domain, "query": query, "target": target, "rank_at_5": rank,
                        "top_five": [[h["id"], h["chunk"]] for h in hits]})
        for hit in hits:
            case = hashlib.sha256(f"{query}|{hit['sha256']}|{hit['chunk']}".encode()).hexdigest()[:16]
            packet.append([case, domain, query, hit["id"], hit["url"], hit["section"],
                           hit["chunk"], hit["text"], hit["rights"], "", ""])
    with (catalogue.ROOT / "review.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        output = csv.writer(stream)
        output.writerow(FIELDS)
        output.writerows([safe_cell(value) for value in row] for row in sorted(packet))
    ranks = [r["rank_at_5"] for r in results]
    return {"queries": len(results), "first": ranks.count(1), "top_five": sum(bool(x) for x in ranks),
            "mrr_at_5": round(sum(1 / r for r in ranks if r) / len(results), 4),
            "review_cases": len(packet), "results": results}


def main():
    index = catalogue.Catalogue()
    domains, stats = verify(index)
    rows = catalogue.manifest()
    report = {**stats, "model": index.model.name, "papers": len(rows), "domains": domains,
              "passages": sum(d["passages"] for d in domains),
              "licences": dict(Counter(r["license"] for r in rows.values())),
              "regional_query_matches": dict(Counter(r["domain"] for r in rows.values() if r["regional_query"])),
              "title_controls": title_controls(index, rows),
              "known_item_test": benchmark(index), "independent_relevance_review": "pending"}
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(report["papers"], report["passages"], {k: v for k, v in report["known_item_test"].items() if k != "results"})


if __name__ == "__main__":
    main()
