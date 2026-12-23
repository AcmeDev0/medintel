from unittest.mock import patch

import pytest

from app.services.research_index import IndexConflict, ResearchIndex


class FixtureModel:
    name = "fixture-v1"

    def split(self, text):
        yield from text.split("|")

    def encode(self, texts):
        return [[1, 0] if "infant" in t or "newborn" in t else [0, 1] for t in texts]


def test_independent_rankings_persistence_and_withdrawal(tmp_path):
    path = tmp_path / "index.sqlite3"
    db = ResearchIndex(path, FixtureModel())
    args = ("one", b"infant ward|infant care", ".md", {"title": "First"})
    version = db.ingest(*args)
    assert version["chunks"] == 2
    assert not db.ingest(*args)["changed"]
    db.ingest("two", b"care protocols", ".txt", {"title": "Second"})
    reopened = ResearchIndex(path, FixtureModel())
    hits = reopened.search("newborn care")
    assert hits[0]["text"] == "infant care"
    assert hits[0]["lexical_rank"] and hits[0]["vector_rank"]
    assert any(h["vector_rank"] is None for h in hits)
    assert any(h["lexical_rank"] is None for h in hits)
    with pytest.raises(IndexConflict):
        reopened.withdraw("one", "stale")
    reopened.withdraw("one", version["sha256"])
    assert reopened.search("infant") == []


def test_replacement_preserves_previous_version_on_failure(tmp_path):
    model = FixtureModel()
    db = ResearchIndex(tmp_path / "test.db", model)
    meta = {"title": "Example"}
    old = db.ingest("doc", b"infant", ".txt", meta)
    with pytest.raises(IndexConflict):
        db.ingest("duplicate", b"infant", ".txt", meta)
    with pytest.raises(IndexConflict):
        db.ingest("doc", b"replacement", ".txt", meta)
    with patch.object(model, "encode", return_value=[[float("nan")]]), pytest.raises(ValueError):
        db.ingest("doc", b"replacement", ".txt", meta, old["sha256"])
    assert db.search("infant")[0]["sha256"] == old["sha256"]
    db.ingest("doc", b"replacement", ".txt", meta, old["sha256"])
    assert not db.search("infant")
    assert db.search("replacement")[0]["text"] == "replacement"
    model.name = "different"
    with pytest.raises(IndexConflict):
        ResearchIndex(tmp_path / "test.db", model)


def test_pmc_import_requires_matching_id_supported_licence_and_body():
    from app.services.pmc import parse

    article = b"""<article xmlns:xlink="http://www.w3.org/1999/xlink"><front><article-meta>
    <article-id pub-id-type="pmcid">PMC123</article-id>
    <title-group><article-title>Example study</article-title></title-group>
    <permissions><copyright-statement>Test</copyright-statement>
    <license xlink:href="https://creativecommons.org/licenses/by/4.0/"/></permissions>
    <abstract><p>Overview</p></abstract></article-meta></front>
    <body><sec><title>Methods</title><p>Original prose.</p></sec></body></article>"""
    metadata, sections = parse(article, "PMC123")
    assert metadata["sections"] == ["Abstract", "Methods"]
    assert "Original prose" in sections[1][1]
    for bad in [article.replace(b"by/", b"by-nc/"), article.replace(b"PMC123", b"PMC124"),
                article.replace(b"body", b"back")]:
        with pytest.raises(ValueError):
            parse(bad, "PMC123")
