import json
from unittest.mock import Mock

import pytest

from scripts.evaluate_answers import evaluate


def test_evaluation_exposes_errors_and_keeps_semantic_review_pending(registered_source):
    cases = [{"id": "a", "question": "What applies?", "reviewer": "Synthetic reviewer",
              "expect_abstention": False, "expected_documents": ["example"]},
             {"id": "b", "question": "Which price?", "reviewer": "Synthetic reviewer",
              "expect_abstention": True, "expected_documents": []}]
    query = Mock(side_effect=[{"abstained": True, "sources": []},
                              {"abstained": False, "sources": [{"doc_id": "other"}]}])
    report = evaluate(json.dumps(cases).encode(), query)
    assert report["unexpected_answers"] == report["false_abstentions"] == 1
    assert report["runs"][0]["missing_documents"] == ["example"]
    assert report["runs"][1]["unexpected_documents"] == ["other"]
    assert report["runs"][1]["claim_support_review"] == "pending"
    with pytest.raises(ValueError, match="unique"):
        evaluate(json.dumps(cases * 2).encode(), query)
    assert query.call_count == 2
