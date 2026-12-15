"""End-to-end local review workflow: persistence, authorization and evidence integrity."""

import csv
import io
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.security import rate_limiter

PROJECT = {
    "name": "Synthetic research project", "intended_use": "Research-only synthetic evaluation example.",
    "clinical_role": "Research demonstration", "users": "Research engineers",
    "population": "Fictional adult population", "owner": "Test owner", "product_version": "0.1",
}
EVIDENCE = {
    "title": "Synthetic validation plan", "reference": "validation-plan.pdf", "version": "v1",
    "owner": "Test owner", "purpose": "Planning the synthetic evaluation",
}


@pytest.fixture
def client(tmp_path, monkeypatch, registered_source):
    monkeypatch.setattr(settings, "WORKBENCH_DB", str(tmp_path / "workbench.sqlite3"))
    monkeypatch.setattr(settings, "ADMIN_API_KEY", "test-admin-secret-key")
    monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", False)
    rate_limiter.reset()
    with TestClient(app, headers={"X-API-Key": "test-admin-secret-key"}) as session:
        yield session


def create(client, **changes):
    response = client.post("/api/projects", json={**PROJECT, **changes})
    assert response.status_code == 201
    project_id = response.json()["id"]
    return client.get(f"/api/projects/{project_id}").json()


def decide(client, snapshot, **changes):
    project_id = snapshot["project"]["id"]
    item = snapshot["items"][0]
    return client.post(f"/api/projects/{project_id}/items/{item['id']}/decisions", json={
        "expected_version": item["version"], "status": "not_applicable", "evidence_ids": [],
        "reviewer": "Test reviewer", "rationale": "Not applicable to this synthetic study scope.", **changes,
    })


def test_all_project_reads_writes_and_exports_require_auth(client, monkeypatch):
    project = create(client)
    project_id = project["project"]["id"]
    with TestClient(app) as anonymous:
        for method, route, payload in (
            ("GET", "/api/projects", None), ("POST", "/api/projects", PROJECT),
            ("GET", f"/api/projects/{project_id}", None),
            ("GET", f"/api/projects/{project_id}/export", None),
            ("POST", f"/api/projects/{project_id}/evidence", EVIDENCE),
            ("POST", f"/api/projects/{project_id}/items", {"title": "Example", "requested_evidence": "A report"}),
            ("POST", f"/api/projects/{project_id}/items/{project['items'][0]['id']}/decisions", {}),
        ):
            assert anonymous.request(method, route, json=payload).status_code == 401
        monkeypatch.setattr(settings, "ADMIN_API_KEY", "")
        assert anonymous.get("/api/projects").status_code == 503


def test_workflow_persists_and_exports_complete_history(client):
    snapshot = create(client)
    project_id = snapshot["project"]["id"]
    assert snapshot["summary"] == {"total": 6, "missing": 6, "evidence_supplied": 0,
                                   "under_review": 0, "reviewer_accepted": 0, "not_applicable": 0}
    assert all(item["basis"] == "planning_prompt" for item in snapshot["items"])
    response = client.post(f"/api/projects/{project_id}/evidence", json=EVIDENCE)
    assert response.status_code == 201
    evidence_id = response.json()["id"]
    assert decide(client, snapshot, status="reviewer_accepted", evidence_ids=[evidence_id]).status_code == 200
    # A new client/new connection sees the same durable record.
    with TestClient(app, headers={"Authorization": "Bearer test-admin-secret-key"}) as second:
        current = second.get(f"/api/projects/{project_id}")
        assert current.headers["cache-control"] == "no-store"
        assert current.json()["summary"]["reviewer_accepted"] == 1
        exported = second.get(f"/api/projects/{project_id}/export").json()
    assert exported["evidence"][0]["id"] == evidence_id
    audit = exported["events"][-1]
    assert audit["before"]["status"] == "missing"
    assert audit["after"]["status"] == "reviewer_accepted"
    assert audit["actor_assurance"] == "self_reported_admin_workspace"
    assert "test-admin-secret-key" not in str(exported)
    with sqlite3.connect(settings.WORKBENCH_DB) as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 1


@pytest.mark.parametrize("status", ["evidence_supplied", "under_review", "reviewer_accepted"])
def test_evidence_statuses_cannot_be_claimed_without_evidence(client, status):
    snapshot = create(client)
    assert decide(client, snapshot, status=status).status_code == 422
    current = client.get(f"/api/projects/{snapshot['project']['id']}").json()
    assert len(current["events"]) == len(snapshot["events"])
    assert current["items"][0]["version"] == 1


def test_not_applicable_and_acceptance_require_meaningful_rationale(client):
    snapshot = create(client)
    assert decide(client, snapshot, rationale="   ").status_code == 422
    assert decide(client, snapshot, reviewer=" ").status_code == 422
    assert decide(client, snapshot).status_code == 200


def test_cross_project_evidence_and_items_rejected(client):
    first, second = create(client), create(client, name="Second project")
    project_id = second["project"]["id"]
    evidence_id = client.post(f"/api/projects/{project_id}/evidence", json=EVIDENCE).json()["id"]
    assert decide(client, first, status="reviewer_accepted", evidence_ids=[evidence_id]).status_code == 422
    wrong_path = f"/api/projects/{project_id}/items/{first['items'][0]['id']}/decisions"
    response = client.post(wrong_path, json={"expected_version": 1, "status": "not_applicable",
                                           "reviewer": "Test reviewer", "rationale": "Not applicable in this context"})
    assert response.status_code == 404


def test_concurrent_decisions_detect_stale_version(client):
    snapshot = create(client)
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(lambda _: decide(client, snapshot), range(2)))
    assert sorted(response.status_code for response in responses) == [200, 409]
    current = client.get(f"/api/projects/{snapshot['project']['id']}").json()
    assert len(current["events"]) == len(snapshot["events"]) + 1


def test_source_link_is_proposed_and_detects_registry_change(client, registered_source):
    snapshot = create(client)
    project_id = snapshot["project"]["id"]
    response = client.post(f"/api/projects/{project_id}/items", json={
        "title": "Example source mapping", "requested_evidence": "A project evidence summary",
        "source": {"doc_id": "example", "locator": "Page 1", "excerpt": "A reviewer checks the project evidence."},
    })
    assert response.status_code == 201
    assert response.json()["source"]["mapping_status"] == "unverified_mapping"
    current = client.get(f"/api/projects/{project_id}").json()
    assert current["items"][-1]["source"]["currency"] == "document_reviewed_mapping_unverified"
    _, write = registered_source
    write(status="superseded")
    current = client.get(f"/api/projects/{project_id}").json()
    assert current["items"][-1]["source"]["currency"] == "changed_since_linked"
    Path(settings.CORPUS_MANIFEST).unlink()
    current = client.get(f"/api/projects/{project_id}").json()
    assert current["items"][-1]["source"]["currency"] == "unavailable"
    assert current["project"]["name"] == PROJECT["name"]


def test_invalid_source_and_overlong_excerpt_rejected(client):
    snapshot = create(client)
    route = f"/api/projects/{snapshot['project']['id']}/items"
    item = {"title": "Example", "requested_evidence": "Some evidence", "source": {
        "doc_id": "unregistered", "locator": "Page 1", "excerpt": "An example excerpt"}}
    assert client.post(route, json=item).status_code == 422
    item["source"] = {"doc_id": "example", "locator": "Page 1", "excerpt": "word " * 26}
    assert client.post(route, json=item).status_code == 422


@pytest.mark.parametrize("dangerous", ["=SUM(1,2)", "  +SUM(1,2)", "@command", "\t=SUM(1,2)"])
def test_csv_neutralizes_spreadsheet_formula_input(client, dangerous):
    snapshot = create(client, name=dangerous)
    response = client.get(f"/api/projects/{snapshot['project']['id']}/export?format=csv")
    assert response.status_code == 200
    rows = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"))))
    assert rows[1][0].startswith("'")
    assert "attachment" in response.headers["content-disposition"]


def test_no_provider_calls_and_safe_html_shell(client):
    with patch("app.services.rag_engine.rag_engine._get_llm") as model:
        create(client)
        model.assert_not_called()
    response = client.get("/workbench")
    assert response.status_code == 200
    assert "test-admin-secret-key" not in response.text
    assert "cdn.jsdelivr" not in response.text
    assert 'src="/static/js/workbench.js"' in response.text


def test_unknown_project_and_extra_claim_fields_rejected(client):
    assert client.get("/api/projects/nonexistent").status_code == 404
    assert client.get("/api/projects/nonexistent/export").status_code == 404
    assert client.post("/api/projects", json={**PROJECT, "is_compliant": True}).status_code == 422
    assert client.post("/api/projects", json={**PROJECT, "name": "   "}).status_code == 422


def test_audit_failure_rolls_back_project_creation(client):
    with patch("app.workbench.event", side_effect=ValueError("synthetic audit failure")):
        assert client.post("/api/projects", json=PROJECT).status_code == 422
    assert client.get("/api/projects").json()["projects"] == []
