import pytest

from app.services.literature import DOMAINS, extract, grade


@pytest.mark.parametrize(("levels", "label"), [
    (["low"] * 4, "Low concern"),
    (["some", "low", "low", "low"], "Some concerns"),
    (["some", "unclear", "low", "low"], "Incomplete"),
    (["some", "unclear", "high", "low"], "High concern"),
])
def test_grade_priorities(levels, label):
    assert grade(dict(zip(DOMAINS, levels, strict=True))) == label


def test_section_context_and_overlapping_passages():
    text = "Limitations This study has several limitations. First, recruitment was restricted to a single site."
    rows = [
        {"body": "Several studies compared treatments with placebo.", "page": 1, "ordinal": 1},
        {"body": text, "page": 2, "ordinal": 2},
        {"body": text, "page": 2, "ordinal": 3},
        {"body": "We enrolled 120 participants.", "page": 3, "ordinal": 4},
    ]
    result = extract(rows, ["Background", "Discussion", "References"])
    assert result["fields"]["Limitations"]["quote"] == text
    assert result["fields"]["Sample size"] is None
    assert result["fields"]["Comparator"] is None
    assert list(result["signals"].values()) == [{"quote": text, "page": 2, "section": "Discussion", "chunk": 2}]


def test_no_gap_from_missing_reporting():
    result = extract([{"body": "Data were collected in 2020.", "page": 1, "ordinal": 1}], [])
    assert not result["signals"]
    assert not any(result["fields"].values())
