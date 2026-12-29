import hashlib
import json
from collections import Counter

import pytest

from app.services import catalogue, pilot
from app.services.medical_terms import Concepts
from scripts.evaluate_pilot import bank, pairs


def test_bank_quotas_unique_and_negatives():
    questions = bank()
    assert len(set(questions.values())) == 100
    assert Counter(key.split("-")[0] for key in questions) == dict.fromkeys(catalogue.LABELS, 20)
    assert sum("203" in q for q in questions.values()) == 10


def test_concepts_are_related_terms_not_text_replacements():
    terms = Concepts("Skin-to-skin care alongside light therapy", ["skin", "care", "light", "therapy"])
    assert "phototherapy" in terms.terms
    assert terms.coverage("Kangaroo mother care combined with phototherapy") == 1
    assert terms.coverage("Phototherapy alone") < 1
    views = Concepts("two mammographic views", ["two", "mammographic", "views"])
    assert views.coverage("Dual-view mammography") == 1
    assert views.coverage("single view") == 0


def test_matched_denominator_disputes_and_immutable_raw_agreement():
    pool = {"k": {"track": "benchmark"}, "h": {"track": "benchmark"}}
    data = {"retrieval": {"q": {"keyword_cases": ["k"], "hybrid_cases": ["k", "h"]}}}
    reviews = {"k": [{"label": "irrelevant"}] * 2, "h": [{"label": "uncertain"}, {"label": "relevant"}]}
    partial = pilot.metrics(pool, reviews, data)
    assert partial["comparison"]["keyword"]["precision_at_5"] is None
    assert partial["tracks"]["benchmark"]["disputed"] == 1
    reviews["h"].append({"label": "relevant"})
    result = pilot.metrics(pool, reviews, data)
    assert result["comparison"]["keyword"]["precision_at_5"] == 0
    assert result["comparison"]["hybrid"]["precision_at_5"] == 0.2
    assert result["agreement"]["benchmark"]["agreement"] == 0.5
    assert pilot.state([{"label": "site", "scope": s} for s in ["incidental", "availability"]])[0] == "disputed"


def test_paired_precision_excludes_controls_and_incomplete_cases():
    pool = {k: {"track": "benchmark"} for k in ("a", "b")}
    reviews = {"a": [{"label": "relevant"}] * 2}
    rows = {qid: {"keyword_cases": [], "hybrid_cases": [key]}
            for qid, key in [("q-01", "a"), ("q-02", "b"), ("q-19", "a")]}
    result = pilot.metrics(pool, reviews, {"retrieval": rows})["paired_precision"]
    assert result == {"questions": 1, "hybrid_minus_keyword": 0.2, "interval_95": None}
    assert pilot.paired_precision([], [])["hybrid_minus_keyword"] is None
    assert pilot.paired_precision([1, 2], [0, 1])["interval_95"] == [-0.2, -0.2]
    assert pilot.paired_precision([1, 0], [0, 1])["interval_95"] == [-0.2, 0.2]


def test_stratified_site_sample():
    rows, signals = {}, {}
    for domain in catalogue.LABELS:
        for n in range(21):
            key = domain + str(n)
            rows[key] = {"domain": domain, "sha256": hashlib.sha256(key.encode()).hexdigest()}
            signals[key] = {"countries": {"Nigeria": ["methods" if n < 11 else "abstract"]}}
    selected = pairs(rows, signals, ["neonatal0"])
    assert len({r["paper"] for r in selected}) == 100
    assert Counter((rows[r["paper"]]["domain"], r["prediction"]) for r in selected) == {
        (domain, flag): 10 for domain in catalogue.LABELS for flag in (True, False)}


def test_version_guard(tmp_path, monkeypatch):
    monkeypatch.setattr(catalogue, "ROOT", tmp_path)
    monkeypatch.setattr(catalogue, "checked_manifest", lambda: {})
    (tmp_path / "pilot.json").write_text(json.dumps({"snapshot": "other"}))
    with pytest.raises(ValueError):
        pilot.load()
