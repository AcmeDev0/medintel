"""Prepare deterministic, checksummed batches for the private cloud index."""

import argparse
import hashlib
import json
import sqlite3
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def prepare(extension=False, regional=False):
    OUT = ROOT / "data" / ("supplement-import" if extension else "lab-import")
    phases = ("phase10i",) if extension else ("phase8", "phase9")
    folder = "lab-extension" if extension else "africa-library"
    if regional:
        OUT = ROOT / "data" / "regional-import"
        folder = "lab-regional"
        phases = ("phase11",)
    OUT.mkdir(exist_ok=True)
    manifest = {
        x["id"]: x["sha256"]
        for phase in phases
        for x in map(
            json.loads, (ROOT / f"corpus/{phase}.jsonl").read_text(encoding="utf8").splitlines()
        )
    }
    db = sqlite3.connect((ROOT / "data" / folder / "index.sqlite3").as_uri() + "?mode=ro", uri=True)
    papers = {key: json.loads(meta) for key, meta in db.execute("select id,metadata from papers")}
    if {k: m["sha256"] for k, m in papers.items()} != manifest or len(papers) != (
        50 if regional else 250 if extension else 2500
    ):
        raise ValueError("Manifest mismatch")
    hashes = []

    def write(batch):
        raw = json.dumps(batch, ensure_ascii=False, separators=(",", ":")).encode()
        hashes.append(hashlib.sha256(raw).hexdigest())
        (OUT / f"{len(hashes)}.json").write_bytes(raw)

    write(
        [
            [k, m["title"], m["rights"], m["sha256"], m["domain"], m["year"]]
            for k, m in sorted(papers.items())
        ]
    )
    cur = db.execute("select paper,ordinal,page,body,vector from passages order by id")
    while batch := cur.fetchmany(300):
        result = []
        for k, n, page, text, vector in batch:
            v = np.frombuffer(vector, dtype="<f4")
            if v.shape != (384,) or not np.isfinite(v).all() or abs(np.linalg.norm(v) - 1) > 0.01:
                raise ValueError("Unexpected embedding")
            result.append(
                [
                    k,
                    n,
                    papers[k]["sections"][page - 1],
                    text,
                    "[" + ",".join(map(str, np.rint(v * 10000).astype(int))) + "]",
                ]
            )
        write(result)
    (OUT / "manifest.json").write_text(json.dumps(hashes), encoding="ascii")
    print(len(hashes), "batches")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--extension", action="store_true")
    prepare(parser.parse_args().extension)
