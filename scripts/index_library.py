"""Build or resume the separate local full-text library."""
import argparse
import hashlib
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from app.config import settings
from app.services import pmc
from app.services.catalogue import ROOT, manifest
from app.services.research_index import MiniLM, ResearchIndex

local = threading.local()


def ingest(row):
    if not hasattr(local, "index"):
        local.index = ResearchIndex(ROOT / "index.sqlite3", MiniLM(settings.RESEARCH_MODEL_DIR))
    key = row["id"]
    raw = (ROOT / (key + ".xml")).read_bytes()
    if hashlib.sha256(raw).hexdigest() != row["sha256"]:
        raise ValueError(f"Digest mismatch for {key}")
    meta, sections = pmc.parse(raw, key)
    meta.update(row, allow_ai=False)
    return local.index.ingest(key, raw, ".xml", meta, sections=sections)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=2)
    args = parser.parse_args()
    expected = manifest()
    chunks = 0
    start = time.monotonic()
    with ThreadPoolExecutor(args.workers) as pool:
        for count, result in enumerate(pool.map(ingest, expected.values()), 1):
            chunks += result["chunks"]
            if count % 10 == 0 or count == len(expected):
                print(count, "papers", chunks, "passages", round(time.monotonic() - start), "s", flush=True)


if __name__ == "__main__":
    main()
