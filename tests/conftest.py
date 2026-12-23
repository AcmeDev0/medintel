"""Synthetic corpus fixtures; no network or provider credentials required."""

import csv
from datetime import date

import pytest

from app.config import settings
from app.corpus import file_hash


@pytest.fixture(autouse=True)
def isolate_cloud(monkeypatch):
    monkeypatch.setattr(settings, "DATABASE_URL", "")
    monkeypatch.setattr(settings, "QUEUE_IMPORTS", False)


@pytest.fixture
def registered_source(tmp_path, monkeypatch):
    source = tmp_path / "source.txt"
    source.write_text("Synthetic example. A reviewer checks the project evidence.", encoding="utf-8")
    manifest = tmp_path / "manifest.csv"
    monkeypatch.setattr(settings, "CORPUS_ROOT", str(tmp_path))
    monkeypatch.setattr(settings, "CORPUS_MANIFEST", str(manifest))
    row = {
        "doc_id": "example", "title": "Synthetic source", "authority": "Test authority",
        "jurisdiction": "Test jurisdiction", "url": "https://example.org/source",
        "local_path": "source.txt", "sha256": file_hash(source),
        "retrieved_at": "2026-01-01T00:00:00Z", "status": "published",
        "effective_date": "", "review_status": "verified", "reviewed_by": "Test reviewer",
        "last_verified": date.today().isoformat(), "licence_note": "Synthetic test only",
        "notes": "",
    }

    def write(**changes):
        row.update(changes)
        with manifest.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(row))
            writer.writeheader()
            writer.writerow(row)
        return manifest

    write()
    return source, write
