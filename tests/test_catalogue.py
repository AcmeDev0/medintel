import hashlib
import json
import sqlite3
from collections import Counter
from unittest.mock import patch

import pytest

from app.services import catalogue, pmc
from app.services.research_index import ResearchIndex
from scripts.collect_library import download, keys
from scripts.score_library import evaluate
from scripts.validate_library import QUESTIONS, safe_cell


def test_frozen_sample_has_five_quotas_and_no_collisions():
    rows = catalogue.manifest()
    assert len(rows) == 2500
    assert Counter(rows[k]["domain"] for k in QUESTIONS) == dict.fromkeys(catalogue.LABELS, 2)
    seen = set()
    for row in rows.values():
        ids = keys(row) | {"pmid:" + row["pmid"]}
        assert len(ids) == 5 and not ids & seen
        assert row["url"] == "https://europepmc.org/articles/" + row["id"]
        assert row["pmid"].isdigit() and row["doi"].startswith("10.")
        seen.update(ids)


@pytest.mark.parametrize("change", [{"is_retracted": True}, {"license_code": "CC BY-NC"},
                                    {"is_pmc_openaccess": False}, {"pmcid": "PMC2"}])
def test_archive_rejections_do_not_request_xml(change):
    info = dict(pmcid="PMC1", is_retracted=False, is_pmc_openaccess=True, license_code="CC BY")
    with patch("scripts.collect_library.request", return_value=json.dumps(info | change)) as request:
        with pytest.raises(ValueError):
            download(None, "PMC1")
        request.assert_called_once()


def test_scoring_keeps_disputes_and_unknowns_out_of_consensus():
    def vote(label):
        return {"label": label, "rationale": "checked source"}

    packet = {str(i): {k: "" for k in ("case", "domain", "query", "pmcid", "url", "section",
                                          "passage", "excerpt", "rights")} for i in range(3)}
    first = {k: row | vote("relevant" if k != "2" else "uncertain") for k, row in packet.items()}
    second = first | {"1": packet["1"] | vote("irrelevant")}
    report = evaluate(packet, first, second)
    assert report["consensus_cases"] == 1 and report["needs_adjudication"] == ["1", "2"]
    assert report["agreement"] == pytest.approx(2 / 3)
    assert report["cohens_kappa"] == pytest.approx(0.5)
    with pytest.raises(ValueError):
        evaluate(packet, first, {})
    assert safe_cell(" =2+3").startswith("'")


class Model:
    name = "example"

    def encode(self, texts):
        return [[1, 0] for text in texts]

    def split(self, text):
        yield text


def example_catalogue(tmp_path, monkeypatch):
    monkeypatch.setattr(catalogue, "ROOT", tmp_path)
    monkeypatch.setattr(catalogue, "encoder", lambda _: Model())
    index = ResearchIndex(tmp_path / "index.sqlite3", Model())
    rows = {}
    for key, domain in (("PMC1", "neonatal"), ("PMC2", "devices")):
        raw = f"""<article xmlns:xlink="http://www.w3.org/1999/xlink"><front><article-meta>
        <article-id pub-id-type="pmcid">{key}</article-id>
        <title-group><article-title>Example {domain}</article-title></title-group>
        <permissions><copyright-statement>Example authors</copyright-statement>
        <license xlink:href="https://creativecommons.org/licenses/by/4.0/"/></permissions>
        <abstract><p>Uganda infants receiving care</p></abstract></article-meta></front>
        <body><sec><title>Methods</title><p>Phototherapy results</p></sec></body></article>""".encode()
        (tmp_path / (key + ".xml")).write_bytes(raw)
        meta, sections = pmc.parse(raw, key)
        rows[key] = dict(id=key, domain=domain, sha256=hashlib.sha256(raw).hexdigest(),
                         title=meta["title"], url=meta["url"], year="2025")
        index.ingest(key, raw, ".xml", {**meta, **rows[key], "allow_ai": False}, sections=sections)
    monkeypatch.setattr(catalogue, "manifest", lambda: rows)
    (tmp_path / "status.json").write_text(json.dumps({"snapshot": catalogue.snapshot_id(rows)}))
    return index, rows


def test_read_only_filtered_search_and_missing_or_changed_papers(tmp_path, monkeypatch):
    index, rows = example_catalogue(tmp_path, monkeypatch)
    sample = catalogue.Catalogue("devices")
    assert {h["id"] for h in sample.search("phototherapy")} == {"PMC2"}
    with sample.connection() as db, pytest.raises(sqlite3.OperationalError):
        db.execute("DELETE FROM papers")
    (tmp_path / "PMC2.xml").write_bytes(b"changed")
    with pytest.raises(ValueError):
        catalogue.source("PMC2")
    index.withdraw("PMC1", rows["PMC1"]["sha256"])
    with pytest.raises(ValueError):
        sample.summary()
    (tmp_path / "status.json").write_text("{}")
    with pytest.raises(ValueError):
        catalogue.source("PMC1")


def test_sample_api_project_boundaries_and_local_map(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from app.config import settings
    from app.main import app

    example_catalogue(tmp_path, monkeypatch)
    monkeypatch.setattr(settings, "WORKBENCH_DB", str(tmp_path / "workbench.sqlite3"))
    monkeypatch.setattr(settings, "ADMIN_API_KEY", "test-admin-secret-key")
    monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", False)
    monkeypatch.setattr(settings, "RESEARCH_INDEX_DIR", str(tmp_path / "projects"))
    monkeypatch.setattr("app.api.fulltext.encoder", lambda _: Model())
    route = "/api/discovery/catalogue"
    with TestClient(app) as client:
        assert client.get(route).status_code in {401, 403}
        assert client.post("/api/discovery/regions", json={}).status_code in {401, 403}
        client.headers.update({"X-API-Key": "test-admin-secret-key"})
        assert len(client.get(route).json()["domains"]) == 2
        assert client.post(route, json={"query": "infants", "domain": "../etc"}).status_code == 422
        regions = "/api/discovery/regions"
        assert client.post(regions, json={"country": "bad-country"}).status_code == 422
        assert client.post(regions, json={}).status_code == 503
        dataset = {"snapshot": catalogue.snapshot_id(catalogue.manifest()),
                   "records": {k: {"countries": {"Uganda": ["abstract"]}, "africa_term": False}
                               for k in catalogue.manifest()}}
        (tmp_path / "regions.json").write_text(json.dumps(dataset))
        assert client.post(regions, json={}).json()["selected"] == 2
        assert client.post(regions, json={"methods": True}).json()["matched"] == 0
        assert client.post(regions, json={"keywords": "phototherapy", "domain": "devices"}).json()["matched"] == 1
        hits = client.post(route, json={"query": "care", "domain": "neonatal"}).json()["hits"]
        assert hits and all(h["id"] == "PMC1" and not h["allow_ai"] for h in hits)
        project = client.post("/api/projects", json={
            "name": "Synthetic project", "intended_use": "For research demonstration only.",
            "clinical_role": "Demonstration", "users": "Researchers", "population": "Synthetic data",
            "owner": "Demo owner", "product_version": "1.0"}).json()
        pid = project["id"]
        with patch("app.api.discovery.live_search", side_effect=AssertionError), patch(
                "app.services.pmc.fetch", side_effect=AssertionError):
            plan = client.post("/api/discovery/plans", json={"project_id": pid, "sample_only": True,
                               "settings": ["Uganda"], "keywords": "phototherapy",
                               "populations": ["infants"], "outcome": "care"}).json()
            assert plan["partial"] and plan["opportunities"][0]["score"] is None
            assert len(plan["opportunities"][0]["papers"]) == 2
            path = f"/api/discovery/fulltext/{pid}"
            assert not client.get(path).json()["documents"]
            assert client.post(path + "/pmc", json={"pmcid": "PMC1", "from_sample": True}).is_success
            assert client.post(path + "/pmc", json={"pmcid": "PMC3", "from_sample": True}).status_code == 422
            assert len(client.get(path).json()["documents"]) == 1
            assert len(client.get(route).json()["domains"]) == 2
