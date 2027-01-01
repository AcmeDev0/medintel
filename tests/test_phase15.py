import csv
import hashlib
import json
import sqlite3
from contextlib import closing

import pytest

from scripts import check_proposals as proposals
from scripts import health_fulltext as library
from scripts import health_release as release
from scripts import score_regulatory as score


def test_pending_only(tmp_path):
    row = dict(
        kind="regulatory",
        market="Nigeria",
        title="Scope",
        edition="Service page",
        rights="link only",
        checked="2025-10-01",
        status="pending",
        url="https://son.gov.ng/mancapservice/",
    )
    path = tmp_path / "nigeria-son.json"
    path.write_text(json.dumps(row))
    assert proposals.check(tmp_path) == 1
    for change in (
        {"status": "verified"},
        {"market": "Ghana"},
        {"url": "https://son.gov.ng.example.org/test"},
        {"url": "http://son.gov.ng/test"},
        {"url": "https://son.gov.ng/test?key=private"},
        {"email": "x"},
    ):
        with pytest.raises(ValueError):
            proposals.validate(row | change)
    with pytest.raises(ValueError):
        proposals.unique([("status", "pending"), ("status", "verified")])
    (tmp_path / "copy.json").write_text(path.read_text())
    with pytest.raises(ValueError):
        proposals.check(tmp_path)


def test_independent_scores(tmp_path):
    packet = tmp_path / "cases.json"
    packet.write_text('[{"id":"NG01"}]')
    digest = hashlib.sha256(packet.read_bytes()).hexdigest()
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"
    for path, critical in ((a, 0), (b, 1)):
        with path.open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(score.COLUMNS)
            writer.writerow([digest, "NG01", 2, 2, 2, 2, 2, critical])
    result = score.compare(packet, a, b)
    assert result["critical"] == result["needs_review"] == result["disagreements"] == ["NG01"]
    assert result["metrics"]["coverage"]["exact_agreement"] == 1
    with pytest.raises(ValueError):
        score.compare(packet, a, a)
    b.write_text(b.read_text().replace(digest, "stale"))
    with pytest.raises(ValueError):
        score.compare(packet, a, b)
    b.write_text(a.read_text().replace(",2,", ",,"))
    with pytest.raises(ValueError):
        score.compare(packet, a, b)


def test_isolated_fulltext(tmp_path):
    with closing(sqlite3.connect(tmp_path / "test.db")) as db:
        library.init(db)
        for i in range(3):
            record = {
                "id": "PMC" + str(i + 1),
                "pmid": str(i),
                "doi": "10.1/" + str(i),
                "sha256": str(i),
            }
            meta = {"rights": "Example Attribution", "sections": ["Abstract", "Results"]}
            sections = [(1, "irrelevant abstract"), (2, "mobility orthosis mobility orthosis")]
            library.store(db, (record, meta, sections))
        matches = library.search(db, "mobility orthosis")
        assert len(matches) == 3 and matches[0][1] == "Results"
        assert matches[0][-1] == "Example Attribution"
        assert dict(release.terms(db))["PMC1"] == [2, "mobility orthosis"]
        with pytest.raises(sqlite3.IntegrityError):
            library.store(db, (record, meta, sections))
        assert db.execute("select count(*) from passages").fetchone()[0] == 6


def test_unverified_article_excluded(monkeypatch):
    def unavailable(*args):
        raise ValueError("Unclear rights or retracted")

    monkeypatch.setattr(library.c, "download", unavailable)
    assert (
        library.fetch(None, ["PMC1", "care", "Example", "Journal", "2025", "10.1/test", "1", False])
        is None
    )
