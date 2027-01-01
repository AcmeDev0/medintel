"""Emit one base64-encoded JSON import batch to an administrator, never user data."""

import argparse
import base64
import json
import sqlite3
from contextlib import closing
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE / "data/health-fulltext"


def batch(offset, size):
    manifest = {
        r["id"]: r["sha256"]
        for r in map(json.loads, (BASE / "corpus/phase15.jsonl").read_text().splitlines())
    }
    with closing(sqlite3.connect((ROOT / "vectors.sqlite3").as_uri() + "?mode=ro", uri=True)) as db:
        rows = []
        for key, digest, record in db.execute(
            "select id,digest,record from vectors order by rowid limit ? offset ?", (size, offset)
        ):
            r = json.loads(record)
            if (
                manifest[key] != digest
                or key != r[0]
                or len(base64.b64decode(r[-1], validate=True)) != 384
            ):
                raise ValueError("Invalid article or vector")
            rows.append([*r, digest])
    return base64.b64encode(
        json.dumps(rows, ensure_ascii=False, separators=(",", ":")).encode()
    ).decode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("offset", type=int)
    parser.add_argument("size", type=int)
    args = parser.parse_args()
    print(batch(args.offset, args.size))
