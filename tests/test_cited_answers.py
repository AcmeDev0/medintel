"""A generation cannot invent a source number, excerpt or uncited answer."""

import json
from unittest.mock import patch

import pytest
from langchain_core.documents import Document
from langchain_core.runnables import RunnableLambda

from app.services.cited_answers import validate_draft
from app.services.rag_engine import rag_engine


def draft(source_id=1, quote="Keep a versioned validation plan.", text="Keep a versioned validation plan."):
    return {"abstain": False, "claims": [{"text": text, "citations": [{"source_id": source_id, "quote": quote}]}]}


DOCUMENTS = [Document(page_content="Keep a versioned validation plan. Record the reviewer and date.")]


def test_cited_claim_accepts_only_real_quote():
    assert validate_draft(json.dumps(draft()), DOCUMENTS) is not None
    assert validate_draft(json.dumps(draft(quote="Keep a versioned\n validation plan.")), DOCUMENTS) is not None


@pytest.mark.parametrize("response", [
    "Free text with no verifiable references.", "```json\n{}\n```", "{}", "[]",
    json.dumps(draft(source_id=99)), json.dumps(draft(source_id=True)),
    json.dumps(draft(quote="There is no need for a validation plan.")),
    json.dumps({"abstain": False, "claims": [{"text": "An unsupported claim", "citations": []}]}),
    json.dumps({"abstain": True, "claims": []}),
])
def test_invalid_drafts_fail_closed(response):
    assert validate_draft(response, DOCUMENTS) is None


def test_shortened_or_contradictory_claim_fails():
    for quote, text in [
        ("Keep ", "Keep "),
        ("Keep a versioned validation plan.", "Do not keep a versioned validation plan."),
        ("Keep a versioned validation plan.", "This product has passed inspection."),
    ]:
        assert validate_draft(json.dumps(draft(quote=quote, text=text)), DOCUMENTS) is None
    docs = [Document(page_content="Do not Keep a versioned validation plan.")]
    assert validate_draft(json.dumps(draft()), docs) is None


def test_one_invented_citation_invalidates_whole_answer():
    response = draft()
    response["claims"].extend(draft(quote="Invented source passage")["claims"])
    assert validate_draft(json.dumps(response), DOCUMENTS) is None


def test_quote_budget_applies_across_claims():
    first = " ".join(f"word{i}" for i in range(15))
    second = " ".join(f"other{i}" for i in range(15))
    response = draft(quote=first)
    response["claims"].extend(draft(quote=second)["claims"])
    assert validate_draft(json.dumps(response), [Document(page_content=first + " " + second)]) is None


def test_engine_withholds_unverifiable_generation():
    with patch.object(rag_engine, "_retrieve_reviewed", return_value=DOCUMENTS), \
            patch.object(rag_engine, "_get_llm", return_value=RunnableLambda(lambda _: "Uncited invented response")):
        result = rag_engine._query_sync("What should I prepare?")
    assert result["abstained"] is True
    assert result["sources"] == []
    assert "Uncited invented response" not in result["answer"]


def test_quote_budget_applies_across_chunks_of_same_document():
    first = " ".join(f"word{i}" for i in range(15))
    second = " ".join(f"other{i}" for i in range(15))
    response = draft(quote=first)
    response["claims"].extend(draft(source_id=2, quote=second)["claims"])
    documents = [Document(page_content=text, metadata={"doc_id": "same"}) for text in (first, second)]
    assert validate_draft(json.dumps(response), documents) is None


def test_references_keep_original_number_when_only_second_source_used():
    documents = [Document(page_content="Unrelated source"), DOCUMENTS[0]]
    with patch.object(rag_engine, "_retrieve_reviewed", return_value=documents), \
            patch.object(rag_engine, "_get_llm", return_value=RunnableLambda(lambda _: json.dumps(draft(source_id=2)))):
        result = rag_engine._query_sync("What should I prepare?")
    assert result["sources"][0]["source_id"] == 2
    assert result["sources"][0]["excerpt"] == "Keep a versioned validation plan."
    assert "[Source 2]" in result["answer"]
