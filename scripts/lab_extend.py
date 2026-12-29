"""Acquire an independent 2026 supplement without changing the blinded pilot."""

import argparse
import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

from app.services.catalogue import manifest
from scripts import collect_library as c
from scripts import expand_library as e
from scripts import index_library as idx

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE / "data/lab-extension"
FROZEN = BASE / "corpus/phase10i.jsonl"


def fetch(client, key):
    try:
        return c.download(client, key)
    except (httpx.HTTPError, ValueError, KeyError):
        return None


def collect(client):
    c.FILTER = c.FILTER.replace("2015-01-01 TO 2025-12-31", "2026-01-01 TO 2026-11-30")
    existing = list(c.records())
    old = list(manifest().values()) + existing
    seen = set().union(*(c.keys(x) | {"pmid:" + x["pmid"]} for x in old))
    regional_only = FROZEN.name == "phase11.jsonl"
    quota = 25 if regional_only else 50
    count = Counter(x["domain"] for x in existing)
    with ThreadPoolExecutor(6) as pool:
        for domain in e.QUERIES:
            for regional in (True,) if regional_only else (True, False):
                queue = e.pages(client, domain, regional)
                while count[domain] < quota:
                    batch = []
                    for r in queue:
                        if (
                            "id:" + r["pmcid"] not in seen
                            and "pmid:" + r["pmid"] not in seen
                            and (
                                r.get("pubYear") == "2026"
                                or (
                                    regional_only
                                    and r.get("pubYear", "") in map(str, range(2015, 2027))
                                )
                            )
                        ):
                            batch.append(r)
                        if len(batch) >= min(15, quota - count[domain]):
                            break
                    if not batch:
                        break
                    for r, raw in zip(
                        batch, pool.map(lambda row: fetch(client, row["pmcid"]), batch), strict=True
                    ):
                        if not raw:
                            continue
                        try:
                            record = c.identify(raw, r, domain, regional)
                        except (ValueError, KeyError):
                            continue
                        keys = c.keys(record) | {"pmid:" + record["pmid"]}
                        if not record["doi"] or keys & seen:
                            continue
                        c.save(record, raw)
                        seen.update(keys)
                        count[domain] += 1
                    print(domain, count[domain], flush=True)
    if count != dict.fromkeys(e.QUERIES, quota):
        raise ValueError(count)
    FROZEN.write_text(
        "".join(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n" for x in c.records()),
        encoding="utf8",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--discover", action="store_true")
    args = parser.parse_args()
    ROOT.mkdir(exist_ok=True)
    c.ROOT = idx.ROOT = ROOT
    with httpx.Client(
        timeout=30, headers={"User-Agent": "MedIntel-Library/1.0 (github.com/AcmeDev0/medintel)"}
    ) as client:
        if args.discover:
            if FROZEN.exists():
                raise ValueError("Supplement already frozen")
            collect(client)
        records = list(map(json.loads, FROZEN.read_text(encoding="utf8").splitlines()))
        for row in records:
            if not (ROOT / (row["id"] + ".xml")).exists():
                c.save(row, c.download(client, row["id"]))
    # Initialise WAL before starting concurrent inserts.
    idx.ingest(records[0])
    with ThreadPoolExecutor(2) as pool:
        for i, _ in enumerate(pool.map(idx.ingest, records[1:]), 2):
            if i % 10 == 0:
                print(i, "indexed", flush=True)


if __name__ == "__main__":
    main()
