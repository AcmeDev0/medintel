"""Integrity, provenance and ingestion policy tests using synthetic source text."""

from datetime import date, timedelta
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import settings
from app.corpus import CorpusEntry, corpus_report, file_hash, read_manifest
from app.ingest import chunk_documents, load_registered_documents, run_ingestion
from app.main import app


def test_reviewed_source_preserves_provenance(registered_source):
    pages = load_registered_documents()
    assert len(pages) == 1
    meta = pages[0].metadata
    assert meta["doc_id"] == "example"
    assert meta["url"] == "https://example.org/source"
    assert meta["reviewed_by"] == "Test reviewer"
    assert meta["manifest_hash"] == file_hash(read_manifest_path())
    assert "local_path" not in meta


def read_manifest_path():
    from pathlib import Path

    return Path(settings.CORPUS_MANIFEST)


@pytest.mark.parametrize("changes", [
    {"review_status": "pending"}, {"review_status": "rejected"},
    {"status": "unknown"}, {"status": "draft"}, {"status": "superseded"},
    {"status": "in_force", "effective_date": (date.today() + timedelta(days=1)).isoformat()},
    {"last_verified": (date.today() + timedelta(days=1)).isoformat()},
])
def test_ineligible_sources_never_indexed(registered_source, changes):
    _, write = registered_source
    write(**changes)
    assert load_registered_documents() == []
    assert corpus_report()["eligible_documents"] == 0


def test_tampered_approved_file_fails_before_vector_mutation(registered_source, monkeypatch):
    source, _ = registered_source
    source.write_text("changed", encoding="utf-8")
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "synthetic-key")
    with patch("app.ingest._get_vectorstore") as store:
        with pytest.raises(ValueError, match="integrity"):
            run_ingestion()
        store.assert_not_called()


def test_missing_approved_file_fails_closed(registered_source):
    source, _ = registered_source
    source.unlink()
    with pytest.raises(ValueError, match="integrity"):
        load_registered_documents()


def test_path_escape_is_rejected(registered_source):
    _, write = registered_source
    write(local_path="../outside.txt", review_status="pending")
    with pytest.raises(ValueError, match="inside corpus root"):
        corpus_report()


def test_verified_record_requires_reviewer(registered_source):
    _, write = registered_source
    write(reviewed_by="")
    with pytest.raises(ValidationError, match="reviewer"):
        read_manifest()


def test_unsafe_url_and_unknown_status_rejected():
    with pytest.raises(ValidationError):
        CorpusEntry(doc_id="unsafe", url="javascript:alert(1)", status="approved")


def test_metadata_change_changes_chunk_identity(registered_source):
    _, write = registered_source
    before = chunk_documents(load_registered_documents())[0].metadata["chunk_id"]
    write(notes="Reviewer corrected the source description")
    after = chunk_documents(load_registered_documents())[0].metadata["chunk_id"]
    assert before != after


def test_duplicate_document_id_rejected(registered_source):
    path = read_manifest_path()
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(lines[1])
    with pytest.raises(ValueError, match="Duplicate"):
        read_manifest()


def test_inventory_api_and_invalid_manifest(registered_source):
    with TestClient(app) as client:
        response = client.get("/api/corpus")
        assert response.status_code == 200
        assert response.json()["eligible_documents"] == 1
        assert "local_path" not in response.text
        read_manifest_path().unlink()
        response = client.get("/api/corpus")
        assert response.status_code == 503
        assert "Traceback" not in response.text
