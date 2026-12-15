"""Deterministic quote checks and source review decisions use only synthetic sources."""

import hashlib
import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from app.config import settings
from app.corpus import file_hash
from app.main import app
from app.source_verification import check_source
from app.workbench import SourceInput, source_snapshot


@pytest.fixture
def source(registered_source):
    return source_snapshot(SourceInput(doc_id="example", locator="Example clause", page=1,
                                       excerpt="A reviewer checks the project evidence."))


def test_exact_quote_match_handles_whitespace_without_erasing_negation(source, registered_source):
    assert check_source(source)["approval_allowed"] is True
    source["excerpt"] = "A reviewer   checks\nthe project evidence."
    assert check_source(source)["quote_matched"] is True
    source["excerpt"] = "A reviewer does not check the project evidence."
    assert check_source(source)["reason"] == "quote_not_found_on_page"


@pytest.mark.parametrize("page,reason", [(None, "page_required"), (0, "page_required"),
                                        (2, "page_out_of_range"), (True, "page_required")])
def test_explicit_correct_page_required(source, page, reason):
    source["page"] = page
    assert check_source(source)["reason"] == reason


def test_pending_document_can_match_but_cannot_be_approved(registered_source):
    _, write = registered_source
    write(review_status="pending")
    source = source_snapshot(SourceInput(doc_id="example", locator="Page 1", page=1,
                                        excerpt="A reviewer checks the project evidence."))
    check = check_source(source)
    assert check["quote_matched"] is True
    assert check["approval_allowed"] is False
    assert check["reason"] == "document_requires_review"


def test_integrity_and_missing_file_fail_closed(source, registered_source):
    path, _ = registered_source
    path.write_text("A reviewer checks the project evidence. Tampered version.", encoding="utf-8")
    assert check_source(source)["reason"] == "integrity_mismatch"
    path.unlink()
    assert check_source(source)["reason"] == "source_file_missing"


def test_source_registry_changes_invalidate_quote_check(source, registered_source):
    _, write = registered_source
    write(notes="Changed review scope")
    assert check_source(source)["reason"] == "source_changed_since_linked"
    Path(settings.CORPUS_MANIFEST).unlink()
    assert check_source(source)["reason"] == "source_unavailable"


def test_synthetic_pdf_matches_only_selected_page(registered_source):
    path, write = registered_source
    writer = PdfWriter()
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                             NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    for sentence in ("Unrelated synthetic first page.", "A reviewer checks the project evidence."):
        page = writer.add_blank_page(width=400, height=400)
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
        content = DecodedStreamObject()
        content.set_data(f"BT /F1 12 Tf 20 350 Td ({sentence}) Tj ET".encode())
        page[NameObject("/Contents")] = content
    output = io.BytesIO()
    writer.write(output)
    pdf_path = path.with_suffix(".pdf")
    pdf_path.write_bytes(output.getvalue())
    write(local_path=pdf_path.name, sha256=file_hash(pdf_path))
    source = source_snapshot(SourceInput(doc_id="example", locator="Example", page=1,
                                        excerpt="A reviewer checks the project evidence."))
    assert check_source(source)["reason"] == "quote_not_found_on_page"
    source["page"] = 2
    assert check_source(source)["approval_allowed"] is True
    source["page"] = 3
    assert check_source(source)["reason"] == "page_out_of_range"


@pytest.mark.parametrize("suffix,content,reason", [
    (".pdf", b"broken PDF", "extraction_failed"),
    (".txt", b"   ", "no_extractable_text"),
    (".html", b"<p>Sample source text</p>", "unsupported_format"),
])
def test_unusable_source_formats_never_approve(registered_source, suffix, content, reason):
    path, write = registered_source
    file = path.with_suffix(suffix)
    file.write_bytes(content)
    write(local_path=file.name, sha256=hashlib.sha256(content).hexdigest())
    source = source_snapshot(SourceInput(doc_id="example", locator="Example", page=1,
                                        excerpt="Sample source text"))
    assert check_source(source)["reason"] == reason


@pytest.fixture
def mapping_client(tmp_path, monkeypatch, registered_source):
    monkeypatch.setattr(settings, "WORKBENCH_DB", str(tmp_path / "reviews.sqlite3"))
    monkeypatch.setattr(settings, "ADMIN_API_KEY", "test-admin-secret-key")
    monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", False)
    with TestClient(app, headers={"X-API-Key": "test-admin-secret-key"}) as client:
        project = client.post("/api/projects", json={
            "name": "Synthetic project", "intended_use": "Synthetic research demonstration only",
            "clinical_role": "Research use", "users": "Researchers", "population": "Synthetic adults",
            "owner": "Example team", "product_version": "v1", "include_planning_prompts": False,
        }).json()
        route = f"/api/projects/{project['id']}"
        item = client.post(route + "/items", json={
            "title": "Example mapping", "requested_evidence": "A project evidence summary",
            "source": {"doc_id": "example", "locator": "Example clause", "page": 1,
                       "excerpt": "A reviewer checks the project evidence."},
        }).json()
        yield client, route, item


def review(client, route, item, **changes):
    return client.post(f"{route}/items/{item['id']}/mapping-reviews", json={
        "expected_version": item["version"], "decision": "accepted", "reviewer": "Example reviewer",
        "rationale": "The synthetic passage supports this evidence request.",
        "applicability_note": "Synthetic guidance used only as a research planning reference, not binding law.",
        **changes,
    })


def test_source_review_records_separate_decision_and_export(mapping_client):
    client, route, item = mapping_client
    check = client.get(f"{route}/items/{item['id']}/source-check")
    assert check.status_code == 200
    assert check.json()["approval_allowed"] is True
    response = review(client, route, item)
    assert response.status_code == 200
    assert response.json()["status"] == "missing"  # Source review never accepts project evidence.
    snapshot = client.get(route).json()
    assert snapshot["items"][0]["source"]["effective_mapping_status"] == "reviewer_accepted_mapping"
    assert snapshot["events"][-1]["action"] == "mapping_review_recorded"
    assert snapshot["events"][-1]["before"]["source"]["mapping_status"] == "unverified_mapping"
    assert "Example reviewer" in client.get(route + "/export?format=csv").text
    assert client.get(route + "/export").json()["items"][0]["source"]["mapping_review"]["verification"]["quote_matched"]
    assert review(client, route, item).status_code == 409


def test_review_is_rechecked_at_submit_and_rejection_remains_available(mapping_client, registered_source):
    client, route, item = mapping_client
    assert client.get(f"{route}/items/{item['id']}/source-check").json()["approval_allowed"]
    path, _ = registered_source
    path.write_text("Changed after preview", encoding="utf-8")
    assert review(client, route, item).status_code == 409
    assert client.get(route).json()["items"][0]["version"] == 1
    response = review(client, route, item, decision="rejected")
    assert response.status_code == 200
    assert response.json()["source"]["mapping_review"]["verification"]["reason"] == "integrity_mismatch"


def test_accepted_mapping_expires_when_source_changes(mapping_client, registered_source):
    client, route, item = mapping_client
    assert review(client, route, item).status_code == 200
    _, write = registered_source
    write(status="superseded")
    snapshot = client.get(route).json()
    source = snapshot["items"][0]["source"]
    assert source["mapping_status"] == "reviewer_accepted_mapping"  # Historical decision retained.
    assert source["effective_mapping_status"] == "needs_re_review"
    assert "needs_re_review" in client.get(route + "/export?format=csv").text


def test_review_endpoints_are_protected_and_validate_rationale(mapping_client):
    client, route, item = mapping_client
    with TestClient(app) as anonymous:
        assert anonymous.get(f"{route}/items/{item['id']}/source-check").status_code == 401
        assert review(anonymous, route, item).status_code == 401
    assert review(client, route, item, applicability_note=" ").status_code == 422
    assert review(client, route, item, reviewer=" ").status_code == 422
    assert client.get(f"{route}/items/nonexistent/source-check").status_code == 404


def test_legacy_mapping_without_page_remains_readable_but_cannot_be_accepted(mapping_client):
    client, route, _ = mapping_client
    item = client.post(route + "/items", json={
        "title": "Legacy item", "requested_evidence": "Example evidence request",
        "source": {"doc_id": "example", "locator": "Page 1", "excerpt": "A reviewer checks the project evidence."},
    }).json()
    assert client.get(route).status_code == 200
    assert review(client, route, item).status_code == 409
