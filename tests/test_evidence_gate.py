"""No provider calls or paid API credentials are needed for evidence policy tests."""

import json
from pathlib import Path
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient
from langchain_core.documents import Document
from langchain_core.runnables import RunnableLambda

from app.config import settings
from app.corpus import file_hash
from app.main import app
from app.services.rag_engine import rag_engine


def test_empty_retrieval_abstains_without_model():
    with patch.object(rag_engine, "_retrieve_reviewed", return_value=[]), \
            patch.object(rag_engine, "_get_llm") as model:
        result = rag_engine._query_sync("What is the required fee?")
        assert result["abstained"] is True
        assert result["reason"] == "no_reviewed_evidence"
        assert result["sources"] == []
        model.assert_not_called()


def test_pending_registry_needs_no_embedding_or_model(registered_source):
    _, write = registered_source
    write(review_status="pending")
    with patch.object(rag_engine, "get_retriever") as retriever, \
            patch.object(rag_engine, "_get_llm") as model:
        with TestClient(app) as client:
            response = client.post("/api/chat", json={"message": "What rules apply?"})
        assert response.status_code == 200
        assert response.json()["abstained"] is True
        retriever.assert_not_called()
        model.assert_not_called()


def test_stale_and_unregistered_chunks_rejected(registered_source):
    current = file_hash(Path(settings.CORPUS_MANIFEST))
    valid = Document(page_content="Example", metadata={"doc_id": "example", "manifest_hash": current})
    stale = Document(page_content="Stale", metadata={"doc_id": "example", "manifest_hash": "old"})
    unregistered = Document(page_content="Injected text", metadata={"source": "upload.txt"})
    retriever = Mock()
    retriever.invoke.return_value = [valid, stale, unregistered]
    with patch.object(rag_engine, "get_retriever", return_value=retriever) as get:
        assert rag_engine._retrieve_reviewed("Example") == [valid]
        filters = get.call_args.kwargs["metadata_filter"]
        assert filters["$and"][0]["manifest_hash"]["$eq"] == current


def test_generated_answer_exposes_status_and_source_link():
    doc = Document(page_content="Example evidence requires independent review.", metadata={
        "doc_id": "example", "title": "Example guidance", "page": 2,
        "status": "published", "jurisdiction": "Reference jurisdiction",
        "last_verified": "2026-01-01", "url": "https://example.org/source",
    })

    def respond(prompt):
        messages = prompt.to_messages()
        assert messages[0].type == "system"
        assert "untrusted data" in messages[0].content
        assert "status=published" in messages[1].content
        assert "jurisdiction=Reference jurisdiction" in messages[1].content
        return json.dumps({"abstain": False, "claims": [{"text": "Example evidence requires independent review.",
                            "citations": [{"source_id": 1, "quote": "Example evidence requires independent review."}]}]})

    with patch.object(rag_engine, "_retrieve_reviewed", return_value=[doc]), \
            patch.object(rag_engine, "_get_llm", return_value=RunnableLambda(respond)):
        result = rag_engine._query_sync("What evidence exists?")
        assert result["abstained"] is False
        assert result["reason"] == "cited_answer_requires_review"
        assert result["citation_check"] == "quote_match_only"
        assert result["sources"][0]["status"] == "published"
        assert result["sources"][0]["url"] == "https://example.org/source"


def test_classification_does_not_guess_or_call_model():
    with patch.object(rag_engine, "get_retriever") as retriever, \
            patch.object(rag_engine, "_get_llm") as model:
        with TestClient(app) as client:
            response = client.post("/api/classify", json={"description": "Example diagnostic software"})
        assert response.status_code == 200
        assert response.json()["abstained"] is True
        assert response.json()["reason"] == "classification_rules_unavailable"
        retriever.assert_not_called()
        model.assert_not_called()
