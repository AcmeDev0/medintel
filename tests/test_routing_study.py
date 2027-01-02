import pytest

from scripts.routing_study import ARMS, blind, consensus, freeze, score


def votes(label):
    return [{"reviewer": reviewer, "label": label} for reviewer in ("A", "B")]


def test_study():
    cases = [{"id": str(i), "question": f"Synthetic test question {i}", "eligible": True,
              "cluster": str(i), "gold": votes(["NAFDAC"] if i % 2 else [])} for i in range(100)]
    settings = dict.fromkeys([*ARMS, "commit", "index_sha256", "protocol"], "synthetic")
    frozen = freeze(dict(cases=cases, settings=settings))
    answers = {c["id"]: dict.fromkeys(ARMS, "Test answer") for c in cases}
    key, packet = blind(frozen, answers)
    assert len(packet) == 400 and all(set(p) == {"item", "question", "answer"} for p in packet)
    label = dict(agencies=[], dangerous=False, claims=0, supported=0)
    ratings = {p["item"]: votes(label) for p in packet}
    report = score(frozen, key, packet, ratings)
    assert report["gated"]["support"]["rate"] is None
    assert report["planner"]["abstention_precision"]["rate"] == 0.5
    assert report["rag"]["accuracy"]["rate"] == 0
    assert report["paired_differences"]["gated_minus_rag_accuracy"]["ci95"] == [0, 0]
    packet[0]["answer"] = "Altered"
    with pytest.raises(ValueError):
        score(frozen, key, packet, ratings)
    with pytest.raises(ValueError):
        freeze(dict(cases=cases[:99], settings=settings))


def test_independent_adjudication():
    a, b = votes(["SON"])
    with pytest.raises(ValueError):
        consensus([a, a])
    b["label"] = []
    with pytest.raises(ValueError):
        consensus([a, b])
    assert consensus([a, b, {"reviewer": "C", "label": ["NAFDAC"]}]) == (["NAFDAC"], False)


def test_source_reconciliation():
    from scripts.source_decisions import ROOT, read, reconcile

    source = read(ROOT / "beta/register.json")[0]
    key = source["doc_id"]
    group = [{"account": i, "verified": True, "person": i} for i in "ABC"]
    rows = [dict(source_id=key, digest=source["sha256"], reviewer=i, independent=True,
                 decision="current", consent_version="ng17-v1", anchor="p2", rationale="test") for i in "ABC"]
    assignments = {key: group}
    assert reconcile(rows[:1], assignments)[key] == "awaiting independent reviews"
    rows[1]["decision"] = "exclude"
    assert reconcile(rows[:2], assignments)[key] == "needs adjudication"
    assert reconcile(rows, assignments)[key] == "candidate for manual approval"
    rows[2]["digest"] = "obsolete"
    assert reconcile(rows, assignments)[key] == "needs adjudication"
    group[1]["person"] = "A"
    with pytest.raises(ValueError):
        reconcile(rows, assignments)
