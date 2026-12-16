"""A broader library must not bypass source scope or review boundaries."""

from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.main import app
from app.services.rag_engine import rag_engine
from scripts.discover_guidance import select_candidates


def candidate(title="Artificial intelligence for drug development", status="Final", media="123"):
    return {"title": f'<a href="/regulatory-information/source">{title}</a>',
            "field_associated_media_2": f'<a href="/media/{media}/download">PDF</a>',
            "field_issue_datetime": "01/01/2025", "field_final_guidance_1": status}


def test_discovery_preserves_draft_and_deduplicates():
    row = candidate(status="Draft")
    result = select_candidates([row, row], [])
    assert len(result) == 1
    assert result[0]["reported_status"] == "publisher_draft"
    assert result[0]["document_type"] == "draft_guidance"
    assert "review_status" not in result[0]
    assert select_candidates([row], result) == []


def test_discovery_excludes_off_topic_and_veterinary_material():
    rows = [candidate("Shell egg storage"), candidate("Veterinary bioequivalence")]
    assert select_candidates(rows, []) == []


def test_discovery_balances_topic_limit():
    rows = [candidate(media=str(i)) for i in range(5)]
    assert len(select_candidates(rows, [], per_topic=2)) == 2


def test_jurisdiction_mismatch_abstains_before_provider(registered_source):
    with patch.object(rag_engine, "get_retriever") as retrieve, patch.object(rag_engine, "_get_llm") as model:
        result = rag_engine._query_sync("What evidence exists?", jurisdiction="Nigeria")
        assert result["abstained"]
        retrieve.assert_not_called()
        model.assert_not_called()


def test_topic_mismatch_abstains_before_provider(registered_source):
    with patch.object(rag_engine, "get_retriever") as retrieve:
        assert rag_engine._retrieve_reviewed("Example", topic="genomics_biomarkers") == []
        retrieve.assert_not_called()


def test_api_passes_explicit_scope():
    with patch.object(rag_engine, "query", new_callable=AsyncMock) as query:
        query.return_value = {"answer": "No evidence", "sources": [], "query": "Research question", "abstained": True}
        with TestClient(app) as client:
            response = client.post("/api/chat", json={"message": "Research question", "jurisdiction": "Nigeria", "topic": "ai_ml"})
        assert response.status_code == 200
        query.assert_awaited_once_with("Research question", jurisdiction="Nigeria", topic="ai_ml")


def test_api_rejects_invalid_topic():
    with TestClient(app) as client:
        assert client.post("/api/chat", json={"message": "Research question", "topic": "../private"}).status_code == 422
