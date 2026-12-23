"""Local source registry. Download success is never evidence of regulatory validity."""

import csv
import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator

from app.config import settings


class CorpusEntry(BaseModel):
    """One source version and its review record, not the document text itself.

    Acquisition fills identity/hash fields. A qualified review supplies status
    and review fields. Keeping these separate prevents 'downloaded' from being
    confused with 'suitable evidence'. See docs/ARCHITECTURE_AND_CODE_GUIDE.md.
    """
    model_config = ConfigDict(extra="forbid")

    doc_id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]*$")
    title: str = Field(min_length=1)
    authority: str = Field(min_length=1)
    jurisdiction: str = Field(min_length=1)
    url: HttpUrl
    local_path: str
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    retrieved_at: str = Field(min_length=1)
    status: Literal["unknown", "draft", "in_force", "published", "superseded"] = "unknown"
    effective_date: date | None = None
    review_status: Literal["pending", "verified", "rejected"] = "pending"
    reviewed_by: str = ""
    last_verified: date | None = None
    licence_note: str = Field(min_length=1)
    notes: str = ""
    topics: str = ""
    document_type: str = "unspecified"
    source_page: str = ""
    reported_status: str = "unconfirmed"
    review_priority: Literal["high", "normal"] = "normal"

    @model_validator(mode="after")
    def validate_review(self):
        if self.review_status == "verified" and (
            not self.reviewed_by.strip() or self.last_verified is None
        ):
            raise ValueError("Verified records need a reviewer and verification date")
        if self.status == "in_force" and self.effective_date is None:
            raise ValueError("In-force records need an effective date")
        return self

    def eligible(self, as_of: date | None = None) -> bool:
        # This is a policy decision only. inspect_entry also checks the local
        # bytes against sha256; both conditions must hold before indexing.
        today = as_of or date.today()
        return (
            self.review_status == "verified"
            and self.status in {"in_force", "published"}
            and self.last_verified is not None
            and self.last_verified <= today
            and (self.effective_date is None or self.effective_date <= today)
        )

    def resolve_file(self, root: Path) -> Path:
        root = root.resolve()
        path = (root / self.local_path.replace("\\", "/")).resolve()
        if not path.is_relative_to(root) or path == root:
            raise ValueError(f"{self.doc_id}: source path must stay inside corpus root")
        return path


def file_hash(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def read_manifest(path: Path | None = None) -> list[CorpusEntry]:
    path = path or Path(settings.CORPUS_MANIFEST)
    with path.open(encoding="utf-8-sig", newline="") as handle:
        entries = []
        seen = set()
        for row in csv.DictReader(handle):
            for key in ("effective_date", "last_verified"):
                if not row.get(key):
                    row[key] = None
            entry = CorpusEntry.model_validate(row)
            if entry.doc_id in seen:
                raise ValueError(f"Duplicate corpus ID: {entry.doc_id}")
            seen.add(entry.doc_id)
            entries.append(entry)
    return entries


def inspect_entry(entry: CorpusEntry, root: Path) -> dict:
    path = entry.resolve_file(root)
    integrity = "missing"
    if path.is_file():
        integrity = "match" if file_hash(path) == entry.sha256 else "mismatch"
    supported = path.suffix.lower() in {".pdf", ".txt", ".md"}
    return {
        "doc_id": entry.doc_id,
        "title": entry.title,
        "authority": entry.authority,
        "jurisdiction": entry.jurisdiction,
        "url": str(entry.url),
        "status": entry.status,
        "review_status": entry.review_status,
        "topics": entry.topics,
        "document_type": entry.document_type,
        "reported_status": entry.reported_status,
        "review_priority": entry.review_priority,
        "last_verified": entry.last_verified.isoformat() if entry.last_verified else None,
        "integrity": integrity,
        "supported_format": supported,
        "eligible_for_indexing": entry.eligible() and integrity == "match" and supported,
    }


def fingerprint(entry):
    return hashlib.sha256(entry.model_dump_json().encode()).hexdigest()


def registry(db=None):
    """Read acquisition data plus latest decisions bound to each exact candidate version."""
    manifest = Path(settings.CORPUS_MANIFEST)
    version = file_hash(manifest)
    entries = read_manifest(manifest)
    if version != file_hash(manifest):
        raise ValueError("Manifest changed while reading")
    if db is None and settings.DATABASE_URL:
        from app.postgres import database
        with database(independent=True) as conn:
            return apply_reviews(conn, entries, version)
    path = Path(settings.WORKBENCH_DB)
    if db is None and not path.exists():
        return entries, version
    if db is None:
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
            if conn.execute("PRAGMA user_version").fetchone()[0] < 2:
                return entries, version
            return apply_reviews(conn, entries, version)
    return apply_reviews(db, entries, version)


def apply_reviews(db, entries, version):
    latest = {doc: (seq, stamp, json.loads(payload)) for seq, doc, stamp, payload in db.execute(
        "SELECT * FROM source_reviews WHERE seq IN (SELECT MAX(seq) FROM source_reviews GROUP BY doc_id)"
    )}
    changes = []
    for index, entry in enumerate(entries):
        if entry.doc_id not in latest:
            continue
        seq, stamp, decision = latest[entry.doc_id]
        changes.append([seq, stamp, decision])
        if stamp != fingerprint(entry):
            entries[index] = entry.model_copy(update={"review_status": "pending", "reviewed_by": "", "last_verified": None})
            continue
        entries[index] = CorpusEntry.model_validate({**entry.model_dump(), **decision["fields"]})
    if changes:
        version = hashlib.sha256((version + json.dumps(changes, sort_keys=True)).encode()).hexdigest()
    return entries, version


def corpus_report() -> dict:
    entries, version = registry()
    root = Path(settings.CORPUS_ROOT)
    records = [inspect_entry(entry, root) for entry in entries]
    return {
        "manifest_hash": version,
        "total_documents": len(records),
        "eligible_documents": sum(record["eligible_for_indexing"] for record in records),
        "pending_review": sum(record["review_status"] == "pending" for record in records),
        "documents": records,
    }


if __name__ == "__main__":
    print(json.dumps(corpus_report(), indent=2))
