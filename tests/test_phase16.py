import copy
import json

import pytest

from scripts.review_candidates import candidate


def packet():
    vote = {"scope": "evaluated", "location": "site", "support": "supported", "quote": "PRIVATE"}
    return {
        "role": "owner",
        "papers": [
            {
                "id": f"PMC100{n}",
                "state": "Agreed",
                "decisions": [
                    {"seat": seat, "reviewer": "identity-" + seat, "verdict": vote.copy()}
                    for seat in ("A", "B")
                ],
            }
            for n in range(1, 6)
        ],
    }


def test_no_raw_decisions_and_no_publication_on_disagreement():
    data = packet()
    assert set(candidate(data).values()) == {"direct"}
    assert "PRIVATE" not in json.dumps(candidate(data))
    row = data["papers"][0]
    row["decisions"][1]["verdict"]["support"] = "unsupported"
    with pytest.raises(ValueError):
        candidate(data)
    third = copy.deepcopy(row["decisions"][1])
    third["seat"] = "C"
    row["decisions"].append(third)
    row["state"] = "Adjudicated"
    with pytest.raises(ValueError):
        candidate(data)
    third["reviewer"] = "independent"
    assert candidate(data)["PMC1001"] == "caution"
    third["verdict"]["support"] = "uncertain"
    with pytest.raises(ValueError):
        candidate(data)


def test_pending_and_incomplete_pilot_rejected():
    data = packet()
    data["papers"][0]["decisions"] = None
    with pytest.raises(ValueError):
        candidate(data)
    data["papers"].pop(0)
    with pytest.raises(ValueError):
        candidate(data)
