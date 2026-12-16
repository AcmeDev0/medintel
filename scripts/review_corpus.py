"""Build a local expert-review queue and coverage inventory, without approving sources."""

import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

from app.config import settings
from app.corpus import file_hash, inspect_entry, read_manifest
from scripts.expand_corpus import HOSTS, pdf_quality


def build_review_queue():
    root = Path(settings.CORPUS_ROOT)
    # Reuse extraction counts only for the same document ID and SHA-256. Local
    # file integrity is still checked below on every run. These cached counts
    # are inventory hints, never evidence eligibility or expert approval.
    extraction_cache = {}
    prior_queue = root / "review_queue.json"
    if prior_queue.exists():
        for row in json.loads(prior_queue.read_text(encoding="utf-8")).get("documents", []):
            if "extraction" in row:
                extraction_cache[(row["doc_id"], row["sha256"])] = row["extraction"]
    prior_downloads = root / "expansion_report.json"
    if prior_downloads.exists():
        for row in json.loads(prior_downloads.read_text(encoding="utf-8")):
            if "entry" in row and "quality" in row:
                extraction_cache[(row["doc_id"], row["entry"]["sha256"])] = row["quality"]
    records = []
    for entry in read_manifest():
        record = {**entry.model_dump(mode="json"), **inspect_entry(entry, root)}
        flags = []
        if urlsplit(str(entry.url)).hostname not in HOSTS:
            flags.append("Confirm primary publisher provenance; current host is not in acquisition allowlist")
        path = entry.resolve_file(root)
        if record["integrity"] != "match":
            flags.append("File missing or hash mismatch")
        elif path.suffix.lower() == ".pdf":
            try:
                cached = extraction_cache.get((entry.doc_id, entry.sha256))
                record["extraction"] = cached if cached is not None else pdf_quality(path.read_bytes())
                record["extraction_counts_source"] = "hash_matched_local_cache" if cached is not None else "fresh_extraction"
                if record["extraction"]["sparse_pages"]:
                    flags.append("Inspect pages with sparse/no extracted text")
            except Exception:
                flags.append("PDF extraction failed; requires manual inspection")
        else:
            flags.append("Unsupported source format; inspect for error/challenge page or replace with official PDF")
        if "draft" in entry.reported_status or "draft" in entry.document_type:
            flags.append("Draft candidate; must not be treated as an in-force requirement")
        if entry.review_status != "verified":
            flags.append("Expert review pending: identity, status, dates, applicability and reuse rights")
        record["review_flags"] = flags
        record["expert_review"] = {
            "reviewer": "", "reviewed_at": "", "decision": "pending",
            "status_evidence_url_or_clause": "", "effective_date_evidence": "",
            "supersedes_or_conflicts_with": "", "nigeria_applicability": "",
            "reuse_rights_assessment": "", "priority_clauses_for_mapping": [], "rationale": "",
        }
        records.append(record)
    records.sort(key=lambda r: (r["review_priority"] != "high", r["jurisdiction"] != "Nigeria", r["doc_id"]))
    catalog_path = root / "catalog.json"
    catalog = json.loads(catalog_path.read_text()) if catalog_path.exists() else []
    ids = {record["doc_id"] for record in records}
    return {
        "manifest_hash": file_hash(Path(settings.CORPUS_MANIFEST)),
        "notice": "Mechanical inventory only. This queue never approves sources or changes the manifest.",
        "total_documents": len(records),
        "eligible_documents": sum(r["eligible_for_indexing"] for r in records),
        "by_authority": dict(Counter(r["authority"] for r in records)),
        "by_jurisdiction": dict(Counter(r["jurisdiction"] for r in records)),
        "by_reported_status": dict(Counter(r["reported_status"] for r in records)),
        "unique_content_hashes": len({r["sha256"] for r in records}),
        "by_topic": dict(Counter(topic for r in records for topic in r["topics"].split(";") if topic)),
        "pdf_pages": sum(r.get("extraction", {}).get("pages", 0) for r in records),
        "pdf_text_pages": sum(r.get("extraction", {}).get("text_pages", 0) for r in records),
        "documents": records,
        "acquisition_gaps": [row for row in catalog if row["doc_id"] not in ids],
    }


def main():
    output = Path(settings.CORPUS_ROOT) / "review_queue.json"
    if output.exists():
        previous = json.loads(output.read_text(encoding="utf-8"))
        if any(any(value not in ("", "pending", []) for value in row.get("expert_review", {}).values())
               for row in previous.get("documents", [])):
            raise ValueError("Review notes exist: preserve the completed queue before regenerating")
    queue = build_review_queue()
    output.write_text(json.dumps(queue, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    # Public aggregate counts contain no reviewer notes or document text. They
    # distinguish a large local inventory from approved, answer-ready coverage.
    coverage = {key: value for key, value in queue.items() if key not in {"documents", "acquisition_gaps"}}
    coverage.update({"generated_at_utc": datetime.now(UTC).isoformat(),
                     "acquisition_gap_count": len(queue["acquisition_gaps"]),
                     "unsupported_formats": sum(not row["supported_format"] for row in queue["documents"]),
                     "integrity_failures": sum(row["integrity"] != "match" for row in queue["documents"])})
    (Path(settings.CORPUS_ROOT) / "coverage.json").write_text(json.dumps(coverage, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(coverage, indent=2))


if __name__ == "__main__":
    main()
