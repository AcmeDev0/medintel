"""Fetch the curated PDF catalog, preserve originals, register pending review only.

Run: python -m scripts.expand_corpus. Does not embed documents or call an LLM.
"""

import argparse
import csv
import hashlib
import io
import json
import os
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import httpx
from pypdf import PdfReader

from app.config import BASE_DIR
from app.corpus import CorpusEntry, read_manifest

ROOT = BASE_DIR / "corpus"
AGENT = "MedIntelResearchBot/0.2"
HOSTS = {"nafdac.gov.ng", "www.nafdac.gov.ng", "ndpc.gov.ng", "www.imdrf.org",
         "www.fda.gov", "www.who.int", "iris.who.int", "cdn.who.int", "nhrec.gov.ng"}
MAX_BYTES = 20 * 1024 * 1024


def allowed_url(url):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname not in HOSTS or parsed.username or parsed.password:
        raise ValueError("URL must use an approved official HTTPS host")
    if parsed.port not in (None, 443):
        raise ValueError("Nonstandard port is not allowed")
    return url


def bounded_get(client, url, limit=MAX_BYTES):
    for _ in range(6):
        allowed_url(url)
        with client.stream("GET", url) as response:
            if response.is_redirect:
                url = urljoin(url, response.headers["location"])
                continue
            response.raise_for_status()
            chunks, size = [], 0
            for chunk in response.iter_bytes():
                size += len(chunk)
                if size > limit:
                    raise ValueError("Download exceeds size limit")
                chunks.append(chunk)
            return b"".join(chunks), str(response.url)
    raise ValueError("Too many redirects")


def pdf_quality(raw):
    if not raw.lstrip().startswith(b"%PDF-"):
        raise ValueError("Response is not a PDF; challenge/error pages are not corpus documents")
    reader = PdfReader(io.BytesIO(raw))
    if reader.is_encrypted or not 1 <= len(reader.pages) <= 500:
        raise ValueError("Encrypted PDF or unsupported page count")
    lengths = [len((page.extract_text() or "").strip()) for page in reader.pages]
    if sum(lengths) < 200:
        raise ValueError("No usable text; manual inspection or OCR required")
    return {"pages": len(lengths), "text_pages": sum(n >= 40 for n in lengths),
            "characters": sum(lengths), "sparse_pages": [i + 1 for i, n in enumerate(lengths) if n < 40]}


def fetch_candidate(candidate):
    doc_id = candidate["doc_id"]
    try:
        url = allowed_url(candidate["url"])
        # Validate the ID before using it as a filename.
        if not doc_id or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789_-" for c in doc_id):
            raise ValueError("Invalid document ID")
        with httpx.Client(timeout=httpx.Timeout(30, connect=10), headers={"User-Agent": AGENT}) as client:
            parts = urlsplit(url)
            robots_url = f"https://{parts.netloc}/robots.txt"
            try:
                robots, _ = bounded_get(client, robots_url, limit=1024 * 1024)
                parser = RobotFileParser()
                parser.parse(robots.decode("utf-8", errors="replace").splitlines())
                if not parser.can_fetch(AGENT, url):
                    raise ValueError("Robots policy disallows download")
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code not in (404, 410):
                    raise
            raw, final_url = bounded_get(client, url)
        quality = pdf_quality(raw)
        digest = hashlib.sha256(raw).hexdigest()
        # Content-addressed names never overwrite an existing source version.
        path = ROOT / "raw" / f"{doc_id}-{digest[:12]}.pdf"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        entry = CorpusEntry(
            doc_id=doc_id, title=candidate["title"], authority=candidate["authority"],
            jurisdiction=candidate["jurisdiction"], url=final_url,
            local_path=path.relative_to(ROOT).as_posix(), sha256=digest,
            retrieved_at=datetime.now(UTC).isoformat(),
            licence_note="Expert to check reuse rights; local research copy only; do not redistribute.",
            notes="Official-host download passed basic PDF/text checks. Identity, currency, applicability and legal status require expert review.",
            topics=candidate["topics"], document_type=candidate["document_type"],
            source_page=candidate.get("source_page", url),
            reported_status=candidate.get("reported_status", "unconfirmed"),
            review_priority=candidate.get("review_priority", "normal"),
        )
        return {"doc_id": doc_id, "status": "downloaded_pending_review", "quality": quality,
                "bytes": len(raw), "entry": entry.model_dump(mode="json")}
    except Exception as exc:
        return {"doc_id": doc_id, "status": "needs_manual_acquisition", "reason": str(exc)[:300]}


def write_manifest(entries, path):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="", dir=path.parent,
                                     suffix=".tmp", delete=False) as handle:
        temp = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=list(CorpusEntry.model_fields))
        writer.writeheader()
        writer.writerows(entry.model_dump(mode="json") for entry in entries)
    os.replace(temp, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", nargs="*", help="Download only these catalog IDs")
    parser.add_argument("--limit", type=int, default=30, choices=range(1, 31), metavar="1..30",
                        help="Acquire at most this many missing candidates per run")
    args = parser.parse_args()
    path = ROOT / "manifest.csv"
    original_hash = hashlib.sha256(path.read_bytes()).hexdigest()
    entries = read_manifest(path)
    existing = {entry.doc_id for entry in entries}
    catalog = json.loads((ROOT / "catalog.json").read_text(encoding="utf-8"))
    candidates = [row for row in catalog if row["doc_id"] not in existing
                  and (args.only is None or row["doc_id"] in args.only)]
    candidates = candidates[:args.limit]
    hashes = {entry.sha256 for entry in entries}
    results = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        for result in pool.map(fetch_candidate, candidates):
            results.append(result)
            print(f"{result['doc_id']}: {result['status']}", flush=True)
            if "entry" in result:
                entry = CorpusEntry.model_validate(result["entry"])
                if entry.sha256 in hashes:
                    result.pop("entry")
                    result["status"] = "duplicate_content_not_registered"
                else:
                    entries.append(entry)
                    hashes.add(entry.sha256)
    if hashlib.sha256(path.read_bytes()).hexdigest() != original_hash:
        raise RuntimeError("Manifest changed during acquisition; refusing to overwrite review edits")
    write_manifest(entries, path)
    report = ROOT / "expansion_report.json"
    previous = {row["doc_id"]: row for row in json.loads(report.read_text())} if report.exists() else {}
    previous.update({row["doc_id"]: row for row in results})
    report.write_text(json.dumps(list(previous.values()), indent=2), encoding="utf-8")
    print(f"Registered {sum('entry' in row for row in results)} new pending sources; {len(entries)} total.")


if __name__ == "__main__":
    main()
