"""Offline checks for acquisition boundaries and preservation of expert notes."""

import json

import httpx
import pytest

from app.corpus import read_manifest
from scripts import expand_corpus, review_corpus
from scripts.expand_corpus import allowed_url, bounded_get, pdf_quality


@pytest.mark.parametrize("url", [
    "http://www.fda.gov/file.pdf", "https://www.fda.gov.evil.example/file.pdf",
    "https://user:password@www.fda.gov/file.pdf", "https://www.fda.gov:8443/file.pdf",
    "https://127.0.0.1/file.pdf",
])
def test_unapproved_urls_rejected(url):
    with pytest.raises(ValueError):
        allowed_url(url)


def test_redirect_cannot_leave_approved_hosts():
    calls = []

    def respond(request):
        calls.append(str(request.url))
        return httpx.Response(302, headers={"location": "https://example.org/file.pdf"})

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        with pytest.raises(ValueError, match="approved"):
            bounded_get(client, "https://www.fda.gov/file.pdf")
    assert calls == ["https://www.fda.gov/file.pdf"]


def test_download_size_is_bounded():
    with httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, content=b"12345"))) as client:
        with pytest.raises(ValueError, match="size limit"):
            bounded_get(client, "https://www.fda.gov/file.pdf", limit=4)


def test_html_error_is_not_a_pdf():
    with pytest.raises(ValueError, match="not a PDF"):
        pdf_quality(b"<html>Access denied</html>")


def test_queue_preserves_expert_notes(registered_source):
    source, _ = registered_source
    output = source.parent / "review_queue.json"
    original = json.dumps({"documents": [{"expert_review": {"rationale": "Review in progress"}}]})
    output.write_text(original, encoding="utf-8")
    with pytest.raises(ValueError, match="Review notes exist"):
        review_corpus.main()
    assert output.read_text(encoding="utf-8") == original


def test_queue_does_not_approve_pending_sources(registered_source):
    _, write = registered_source
    write(review_status="pending", reviewed_by="", last_verified="")
    queue = review_corpus.build_review_queue()
    assert queue["eligible_documents"] == 0
    assert queue["documents"][0]["expert_review"]["decision"] == "pending"
    assert queue["documents"][0]["review_status"] == "pending"


def test_duplicate_bytes_do_not_inflate_registry(registered_source, monkeypatch):
    source, _ = registered_source
    existing = read_manifest()[0]
    duplicate = existing.model_copy(update={"doc_id": "another_id"})
    (source.parent / "catalog.json").write_text(json.dumps([{"doc_id": "another_id"}]), encoding="utf-8")
    monkeypatch.setattr(expand_corpus, "ROOT", source.parent)
    monkeypatch.setattr("sys.argv", ["expand_corpus"])
    monkeypatch.setattr(expand_corpus, "fetch_candidate", lambda _: {
        "doc_id": "another_id", "status": "downloaded_pending_review",
        "entry": duplicate.model_dump(mode="json"),
    })
    expand_corpus.main()
    assert len(read_manifest()) == 1
    report = json.loads((source.parent / "expansion_report.json").read_text())
    assert report[0]["status"] == "duplicate_content_not_registered"
