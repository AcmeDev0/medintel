"""Build an isolated, resumable lexical full-text supplement. Never modify pilot tables."""

import argparse
import json
import re
import sqlite3
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from contextlib import closing
from itertools import zip_longest
from pathlib import Path

import httpx

from app.services import pmc
from scripts import collect_library as c

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE / "data" / "health-fulltext"


def fetch(client, row):
    key, domain, _, journal, year, doi, pmid, regional = row
    try:
        raw = c.download(client, key)
        rec = c.identify(
            raw,
            dict(pmcid=key, pmid=pmid, doi=doi, pubYear=year, journalTitle=journal),
            domain,
            regional,
        )
        meta, sections = pmc.parse(raw, key)
        if meta.get("doi", "").strip().lower() != doi.lower():
            return None
        return rec, meta, sections
    except (httpx.HTTPError, ValueError, KeyError):
        return None


def init(db):
    db.executescript("""
    PRAGMA journal_mode=WAL;
    CREATE TABLE IF NOT EXISTS docs(id TEXT PRIMARY KEY,doi TEXT UNIQUE,pmid TEXT UNIQUE,
      digest TEXT UNIQUE,meta TEXT NOT NULL,rights TEXT NOT NULL);
    CREATE VIRTUAL TABLE IF NOT EXISTS passages USING fts5(paper UNINDEXED,section UNINDEXED,body);
    """)


def store(db, result):
    rec, meta, sections = result
    with db:
        db.execute(
            "INSERT INTO docs VALUES(?,?,?,?,?,?)",
            (
                rec["id"],
                rec["doi"],
                rec["pmid"],
                rec["sha256"],
                json.dumps(rec, ensure_ascii=False),
                meta["rights"],
            ),
        )
        db.executemany(
            "INSERT INTO passages VALUES(?,?,?)",
            ((rec["id"], meta["sections"][i - 1], body) for i, body in sections),
        )


def fetch_batch(rows):
    with (
        httpx.Client(
            timeout=20, headers={"User-Agent": "MedIntel/1.0 (github.com/AcmeDev0/medintel)"}
        ) as client,
        ThreadPoolExecutor(8) as pool,
    ):
        return list(pool.map(lambda row: fetch(client, row), rows))


def collect(db, target, *, restore=False):
    receipts = {}
    if restore:
        lines = (BASE / "corpus/phase15.jsonl").read_text(encoding="utf8").splitlines()
        for line in lines:
            entry = json.loads(line)
            receipts[entry["id"]] = entry
        if len(receipts) != target or len(lines) != target:
            raise ValueError("Unexpected manifest size")
        for key, digest in db.execute("SELECT id,digest FROM docs"):
            if receipts.get(key, {}).get("sha256") != digest:
                raise ValueError("Use a separate, clean index for this snapshot")
    seen = {r[0] for r in db.execute("SELECT id FROM docs")}
    attempted = set(seen)
    with ProcessPoolExecutor(3) as pool:
        while len(seen) < target:
            rows = json.loads((BASE / "beta/health.json").read_text(encoding="utf8"))
            groups = {}
            for row in rows:
                if row[0] not in attempted and (not restore or row[0] in receipts):
                    groups.setdefault(row[1], []).append(row)
            queue = [r for batch in zip_longest(*groups.values()) for r in batch if r]
            if not queue:
                break
            start = len(seen)
            for i in range(0, min(len(queue), 960), 96):
                batch = queue[i : i + min(96, target - len(seen))]
                attempted.update(r[0] for r in batch)
                for results in pool.map(fetch_batch, [batch[j::3] for j in range(3)]):
                    for result in results:
                        if result:
                            record = result[0]
                            if restore and any(
                                record[k] != receipts[record["id"]][k]
                                for k in ("sha256", "license")
                            ):
                                raise ValueError(
                                    "Article or licence changed. Review before restoring."
                                )
                            store(db, result)
                            seen.add(result[0]["id"])
                print(len(seen), "indexed", flush=True)
                if len(seen) == start and i >= 96:
                    raise RuntimeError("No verified papers")
                if len(seen) >= target:
                    return
    if len(seen) < target:
        raise RuntimeError("Insufficient eligible records. Resume after collecting more metadata.")


def search(db, query):
    terms = re.findall(r"\w+", query)[:12]
    if not terms:
        raise ValueError("Enter search terms")
    return db.execute(
        """SELECT paper,section,snippet(passages,2,'[',']','…',32),rights
        FROM passages JOIN docs ON paper=id WHERE passages MATCH ? ORDER BY rank LIMIT 10""",
        (" AND ".join('"' + t + '"' for t in terms),),
    ).fetchall()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", type=int, default=7200)
    parser.add_argument("--search")
    parser.add_argument("--restore", action="store_true")
    args = parser.parse_args()
    ROOT.mkdir(exist_ok=True)
    with closing(sqlite3.connect(ROOT / "index.sqlite3")) as db:
        init(db)
        if args.search:
            for row in search(db, args.search):
                print(*row)
            return
        collect(db, args.target, restore=args.restore)
        print(
            db.execute("SELECT COUNT(DISTINCT paper),COUNT(*) FROM passages").fetchone(), flush=True
        )


if __name__ == "__main__":
    main()
