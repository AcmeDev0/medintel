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
        assert db.execute("PRAGMA user_version").fetchone()[0] == 3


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


def test_research_background_is_scoped_and_cannot_satisfy_evidence(client, monkeypatch):
    monkeypatch.setattr(settings, "RESEARCH_COLLECTION", str(Path("app/example_research.json")))
    route = "/api/projects/research/catalogue"
    assert client.get(route, headers={"X-API-Key": "wrong"}).status_code == 401
    catalogue = client.get(route)
    assert catalogue.headers["cache-control"] == "no-store"
    data = catalogue.json()
    assert data["synthetic"] and data["records"][1]["access"] == "metadata only"
    project = create(client)
    base = "/api/projects/" + project["project"]["id"]
    tail = "/items/" + project["items"][0]["id"] + "/research"
    payload = {"study_id": "demo-1", "revision": data["revision"],
               "recorder": "Test user", "rationale": "Investigate power supply limitations."}
    other = create(client)["project"]["id"]
    assert client.post("/api/projects/" + other + tail, json=payload).status_code == 404
    assert client.post(base + tail, json={**payload, "revision": "0"*64}).status_code == 409
    assert client.post(base + tail, json={**payload, "study_id": "unknown"}).status_code == 404
    assert client.post(base + tail, json=payload).status_code == 201
    assert client.post(base + tail, json=payload).status_code == 409
    record = client.get(base + "/export").json()
    assert record["summary"] == project["summary"]
    assert record["evidence"] == []
    study = record["items"][0]["research"][0]
    assert study == record["events"][-1]["after"]
    assert "abstract" not in study and study["synthetic"]
    assert "demo-1" in client.get(base + "/export?format=csv").text
    assert decide(client, record, status="reviewer_accepted").status_code == 422


def test_invalid_collection_does_not_disable_workbench(client, tmp_path, monkeypatch):
    import json

    path = tmp_path / "collection.json"
    monkeypatch.setattr(settings, "RESEARCH_COLLECTION", str(path))
    route = "/api/projects/research/catalogue"
    assert client.get(route).status_code == 503
    data = json.loads(Path("app/example_research.json").read_text())
    data["records"].append(data["records"][0])
    path.write_text(json.dumps(data))
    assert client.get(route).status_code == 503
    data["records"].pop()
    data.pop("permission_reference")
    path.write_text(json.dumps(data))
    assert client.get(route).status_code == 503
    assert create(client)["items"]


def account(client, username, role="researcher"):
    response = client.post("/api/projects/accounts", json={"username": username, "role": role})
    assert response.status_code == 201
    assert response.headers["cache-control"] == "no-store"
    return {"X-API-Key": response.json()["key"]}


def test_private_projects_sharing_and_revocation(client):
    alice = account(client, "alice")
    bob = account(client, "bob", "expert")
    assert client.post("/api/projects/accounts", headers=bob,
                       json={"username": "test", "role": "expert"}).status_code == 403
    project = client.post("/api/projects", headers=alice, json=PROJECT).json()
    base = "/api/projects/" + project["id"]
    snapshot = client.get(base, headers=alice).json()
    item = base + "/items/" + snapshot["items"][0]["id"]
    for headers in [bob, {}]:
        assert client.get("/api/projects", headers=headers).json()["projects"] == []
        for suffix in ["", "/export", "/export?format=csv"]:
            assert client.get(base + suffix, headers=headers).status_code == 404
        assert client.get(item + "/source-check", headers=headers).status_code == 404
        assert client.post(base + "/evidence", json=EVIDENCE, headers=headers).status_code == 404
    grant = {"username": "bob", "access": "editor"}
    assert client.post(base + "/members", json=grant, headers=alice).status_code == 200
    assert client.post(base + "/members", json=grant, headers=bob).status_code == 403
    result = client.post(item + "/decisions", headers=bob, json={
        "expected_version": 1, "reviewer": "alice", "status": "missing",
        "rationale": "Still awaiting evidence."})
    assert result.json()["reviewer"] == "bob"
    audit = client.get(base + "/export", headers=alice).json()["events"][-1]
    assert audit["actor"] == "bob" and audit["actor_assurance"] == "personal_access_key"
    assert client.post(base + "/members", headers=alice, json={**grant, "access": "remove"}).is_success
    assert client.get(base, headers=bob).status_code == 404
    replacement = client.post("/api/projects/accounts/rotate", json={"username": "alice"}).json()
    assert client.get(base, headers=alice).status_code == 401
    fresh = {"X-API-Key": replacement["key"]}
    assert client.get(base, headers=fresh).is_success
    assert client.post("/api/projects/accounts/disable", json={"username": "alice"}).is_success
    assert client.get(base, headers=fresh).status_code == 401


def test_legacy_assignment(client):
    base = "/api/projects/" + create(client)["project"]["id"]
    # Reproduce the previous schema using only this test's disposable database.
    with sqlite3.connect(settings.WORKBENCH_DB) as db:
        db.executescript("DROP TABLE members; DROP TABLE accounts; DROP TABLE source_reviews; PRAGMA user_version = 1;")
    user = account(client, "newowner")
    assert client.get(base, headers=user).status_code == 404
    assert client.post(base + "/members", json={"username": "newowner", "access": "owner"}).is_success
    assert client.get(base).status_code == 404
    assert client.get(base, headers=user).json()["members"] == [{"username": "newowner", "access": "owner"}]


def test_expert_gate_and_withdrawal(client, registered_source):
    from app.ingest import load_registered_documents

    source, write = registered_source
    write(review_status="pending", reviewed_by="", last_verified="")
    expert = account(client, "expert1", "expert")
    route = "/api/source-reviews"
    assert client.get(route).status_code == 403
    assert client.get(route, headers=account(client, "student")).status_code == 403
    queue = client.get(route, headers=expert).json()
    data = {"revision": queue["revision"], "decision": "verified", "status": "published",
            "rationale": "Confirmed publisher and current version.", "rights": "Synthetic test",
            "original_checked": True, "currency_checked": True, "reuse_confirmed": True}

    def submit(**changes):
        return client.post(route + "/example", headers=expert, json={**data, **changes})

    preview = route + "/example/page?page=1&revision=" + queue["revision"]
    assert client.get(preview).status_code == 403
    assert "Synthetic example" in client.get(preview, headers=expert).json()["text"]
    assert submit(reuse_confirmed=False).status_code == 422
    assert submit(status="draft").status_code == 422
    assert submit(status="in_force").status_code == 422
    original = source.read_bytes()
    source.write_text("Changed")
    assert submit().status_code == 409
    source.write_bytes(original)
    assert submit().status_code == 201
    assert client.get(preview, headers=expert).status_code == 409
    assert submit().status_code == 409
    docs = load_registered_documents()
    assert docs[0].metadata["reviewed_by"] == "expert1"
    current = client.get(route, headers=expert).json()
    assert current["revision"] == docs[0].metadata["manifest_hash"]
    assert current["documents"][0]["eligible_for_indexing"]
    assert submit(revision=current["revision"], decision="rejected").status_code == 201
    assert load_registered_documents() == []
    assert len(client.get(route, headers=expert).json()["documents"][0]["history"]) == 2
    write(title="Replacement", review_status="verified", reviewed_by="Old", last_verified="2025-01-01")
    assert load_registered_documents() == []


def test_pilot_hold_is_version_specific_and_blocks_api_approval(client, registered_source, monkeypatch):
    from app.api.reviews import PILOT
    from app.corpus import file_hash

    source, write = registered_source
    write(review_status="pending", reviewed_by="", last_verified="")
    user = account(client, "pilotexpert", "expert")
    route = "/api/source-reviews"
    monkeypatch.setitem(PILOT, "example", {"sha256": file_hash(source), "hold": "Unresolved dates"})
    queue = client.get(route, headers=user).json()
    assert queue["documents"][0]["pilot"]["hold"] == "Unresolved dates"
    body = {"revision": queue["revision"], "decision": "verified", "status": "published",
            "rationale": "Test the version-specific approval hold.", "rights": "Test only",
            "original_checked": True, "currency_checked": True, "reuse_confirmed": True}
    assert client.post(route + "/example", headers=user, json=body).status_code == 409
    assert client.post(route + "/example", headers=user, json={**body, "decision": "pending"}).is_success
    source.write_text("New synthetic source")
    write(sha256=file_hash(source))
    assert client.get(route, headers=user).json()["documents"][0]["pilot"] is None


def test_discovery_saves_only_to_member_project(client, monkeypatch):
    monkeypatch.setattr(settings, "RESEARCH_COLLECTION", str(Path("app/example_research.json")))
    assert "ClinicalTrials.gov" in client.get("/research").text
    snapshot = create(client)
    pid = snapshot["project"]["id"]
    body = {"keywords": "phototherapy", "focus": "power", "library": "local",
            "project_id": pid, "synthesize": True}
    with patch("app.api.discovery.generate") as model, patch("app.api.discovery.pubmed") as remote:
        result = client.post("/api/discovery/search", json=body).json()
        assert result["sample"] == 2 and result["mentions"] == 1 and result["synthetic"]
        assert client.post("/api/discovery/search", headers=account(client, "outsider"),
                           json={**body, "library": "pubmed"}).status_code == 404
        remote.assert_not_called()
        model.assert_not_called()
    saved = client.get("/api/projects/" + pid + "/export").json()
    assert saved["items"][-1]["status"] == "missing"
    event = saved["events"][-1]
    assert event["action"] == "literature_search"
    assert "excerpt" not in event["after"]["records"][0]
    assert saved["evidence"] == []
    path = "/api/discovery/" + pid + "/" + result["item_id"] + "/appraisals"
    assessment = {"decision": "broaden_search", "rationale": "Check other terms and databases for this topic."}
    reviewer = account(client, "methods", "research_reviewer")
    assert client.post(path, json=assessment).status_code == 403
    assert client.get("/api/source-reviews", headers=reviewer).status_code == 403
    assert client.post(path, headers=reviewer, json=assessment).status_code == 404
    assert client.post("/api/projects/" + pid + "/members", json={"username": "methods", "access": "editor"}).is_success
    assert client.post(path, headers=reviewer, json=assessment).status_code == 201
    updated = client.get("/api/projects/" + pid).json()
    assert updated["events"][-1]["actor"] == "methods"
    assert updated["items"][-1]["status"] == "missing"


def test_literature_filters_and_excerpt_checks(client, monkeypatch):
    import json

    import httpx
    from langchain_core.runnables import RunnableLambda

    from app.services.rag_engine import rag_engine

    monkeypatch.setattr(settings, "GEMINI_API_KEY", "synthetic")
    row = {"source": "MED", "id": "100", "doi": "test", "title": "Test paper",
           "abstractText": "Limited sample size in one setting.", "license": "cc by"}
    rows = [row, {**row, "id": "101"}, {**row, "id": "102", "doi": "other",
            "license": "unknown", "abstractText": "Private material"},
            {**row, "id": "103", "doi": "retracted", "pubTypeList": {"pubType": ["Retracted Publication"]}}]

    def response(prompt):
        assert "Private material" not in prompt.to_string()
        return json.dumps({"abstain": False, "claims": [{"text": "Limited sample size in one setting.",
                           "citations": [{"source_id": 1, "quote": "Limited sample size in one setting."}]}]})

    request = {"keywords": "pilot", "library": "pubmed", "synthesize": True}
    with patch("app.api.discovery.httpx.stream") as stream, patch.object(
        rag_engine, "_get_llm", return_value=RunnableLambda(response)
    ):
        stream.return_value.__enter__.return_value.iter_bytes.return_value = [
            json.dumps({"hitCount": 4, "resultList": {"result": rows}}).encode()]
        result = client.post("/api/discovery/search", json=request).json()
        assert result["sample"] == 2 and result["abstracts"] == 1
        assert result["claims"][0]["citations"][0]["id"] == "PMID 100"
        assert "Private material" not in str(result)
        stream.side_effect = httpx.ConnectError("offline")
        assert client.post("/api/discovery/search", json=request).status_code == 503


def test_fulltext_permissions_and_review_snapshot(client, monkeypatch, tmp_path):
    class Model:
        name = "testing"

        def split(self, text):
            yield text

        def encode(self, texts):
            return [[1, 0] for text in texts]

    monkeypatch.setattr(settings, "RESEARCH_INDEX_DIR", str(tmp_path / "index"))
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "mock-key")
    monkeypatch.setattr("app.api.fulltext.encoder", lambda _: Model())
    pid = create(client)["project"]["id"]
    route = "/api/discovery/fulltext/" + pid
    editor = account(client, "editor")
    assert client.get(route, headers=editor).status_code == 404
    assert client.post("/api/projects/" + pid + "/members",
                       json={"username": "editor", "access": "editor"}).is_success
    fields = {"title": "Sample study", "paper_id": "ref1", "url": "https://example.org/paper",
              "rights": "Synthetic study"}
    files = {"file": ("test.md", b"Private passage about the sample.", "text/markdown")}
    assert client.get(route, headers=editor).json()["owner"] is False
    assert client.get(route).json()["owner"] is True
    assert client.post(route + "/documents", data=fields, files=files).status_code == 422
    fields["permitted"] = "on"
    assert client.post(route + "/documents", headers=editor, data=fields, files=files).status_code == 403
    upload = client.post(route + "/documents", data=fields, files=files)
    assert upload.is_success, upload.text
    payload = {"query": "sample", "synthesize": True, "save": True}
    with patch("app.api.fulltext.generate", return_value=[]) as generate:
        result = client.post(route + "/ask", headers=editor, json=payload).json()
        assert result["hits"][0]["page"] == 1
        generate.assert_not_called()
        fields.update(paper_id="ref2", allow_ai="on")
        assert client.post(route + "/documents", data=fields,
                           files={"file": ("public.txt", b"Public sample text")}).is_success
        assert client.post(route + "/ask", headers=editor, json=payload).is_success
        assert [s["id"] for s in generate.call_args.args[1]] == ["ref2"]
    export = client.get("/api/projects/" + pid + "/export").json()
    assert export["events"][-1]["after"]["records"][0]["locator"]
    assert "Private passage" not in str(export)
    other = create(client)["project"]["id"]
    assert not client.get("/api/discovery/fulltext/" + other).json()["documents"]
    version = {"id": "ref1", "sha256": upload.json()["sha256"]}
    assert client.post(route + "/withdraw", headers=editor, json=version).status_code == 403
    assert client.post(route + "/withdraw", json=version).is_success
    assert [d["id"] for d in client.get(route).json()["documents"]] == ["ref2"]


def test_study_comparison_and_grading(client, monkeypatch, tmp_path):
    class Model:
        name = "testing"

        def split(self, text):
            yield text

        def encode(self, texts):
            return [[1, 0] for text in texts]

    monkeypatch.setattr(settings, "RESEARCH_INDEX_DIR", str(tmp_path / "index"))
    monkeypatch.setattr("app.api.fulltext.encoder", lambda _: Model())
    pid = create(client)["project"]["id"]
    route = "/api/discovery/fulltext/" + pid
    reviewer = account(client, "methods", "research_reviewer")
    quote = "Our small sample was a limitation."

    def upload(name, text, previous=""):
        response = client.post(route + "/documents",
                               data={"paper_id": name, "title": "Sample " + name, "rights": "Synthetic",
                                     "permitted": "on", "url": "https://example.org/", "previous": previous},
                               files={"file": ("test.md", text.encode())})
        assert response.is_success, response.text
        return {"id": name, "sha256": response.json()["sha256"]}

    a = upload("one", "We enrolled 45 patients in a cohort study. " + quote + " " + quote)
    b = upload("two", "Further studies with a larger sample are needed.")
    body = {"papers": [a, b], "question": "Do outcomes differ by site?"}
    assert client.post(route + "/compare", headers=reviewer, json=body).status_code == 404
    assert client.post(route + "/compare", json={**body, "papers": [a, a]}).status_code == 422
    report = client.post(route + "/compare", json=body).json()
    assert report["records"][0]["fields"]["Sample size"]["quote"].startswith("We enrolled 45")
    assert report["not_detected"]["Sample size"] == ["two"]
    assert [s["id"] for s in report["gaps"][0]["support"]] == ["one", "two"]
    assert not report["records"][0]["grades"]
    grade = {**a, "question": body["question"], "quote": quote, "chunk": 1, "bias": "low",
             "directness": "some", "precision": "high", "measurement": "unclear",
             "rationale": "A small sample may limit precision."}
    assert client.post(route + "/grades", json=grade).status_code == 403
    assert client.post(route + "/grades", json=grade, headers=reviewer).status_code == 404
    assert client.post("/api/projects/" + pid + "/members",
                       json={"username": "methods", "access": "editor"}).is_success
    assert client.get(route, headers=reviewer).json()["can_grade"]
    assert client.post(route + "/grades", headers=reviewer, json={**grade, "quote": "An invented finding."}).status_code == 422
    assert client.post(route + "/grades", headers=reviewer, json=grade).status_code == 201
    changed = client.post(route + "/compare", json={**body, "question": "Another question?"}).json()
    assert not changed["records"][0]["grades"]
    saved = client.post(route + "/compare", json={**body, "save": True}).json()
    assessment = saved["records"][0]["grades"][0]
    assert assessment["reviewer"] == "methods" and assessment["label"] == "High concern"
    replacement = upload("one", "A new paper version with unrelated prose.", a["sha256"])
    assert client.post(route + "/compare", json=body).status_code == 409
    assert client.post(route + "/grades", headers=reviewer, json=grade).status_code == 409
    current = client.post(route + "/compare", json={**body, "papers": [replacement, b]}).json()
    assert not current["records"][0]["grades"]
    export = client.get("/api/projects/" + pid + "/export").json()
    assert export["events"][-1]["after"] == saved
    assert export["items"][-1]["status"] == "missing"
    path = "/api/discovery/" + pid + "/" + saved["item_id"] + "/appraisals"
    assert client.post(path, headers=reviewer, json={"decision": "investigate",
                       "rationale": "Check other studies for sample sizes."}).status_code == 201


def test_research_planning(client, monkeypatch):
    from fastapi import HTTPException

    pid = create(client)["project"]["id"]
    reviewer = account(client, "planner", "research_reviewer")
    body = {"project_id": pid, "keywords": "school survey", "settings": ["Nigeria|Nigerian", "Ghana"],
            "populations": ["students|pupils", "adults"], "outcome": "attendance"}
    route = "/api/discovery/plans"
    paper = {"id": "PMID 1", "title": "Nigerian pupils and attendance", "doi": "10.1/AA", "url": "https://example.org",
             "excluded": False, "abstract": "Private unrelated content. Future research should check attendance."}
    second = {**paper, "doi": "https://doi.org/10.1/aa", "id": "PMC:1", "abstract": ""}
    excluded = {**paper, "id": "PMID 2", "doi": "", "title": "Ghana students"}
    trial = {**second, "id": "NCT12345678", "doi": "", "title": "Attendance of pupils", "countries": ["Nigeria"]}

    def lookup(terms, broad=False, *, keep_duplicates=False):
        assert terms == ["school", "survey"] and keep_duplicates
        return ([second, {**excluded, "excluded": True}] if broad else [paper, excluded]), 2, "query"

    monkeypatch.setattr("app.api.discovery.pubmed", lookup)
    monkeypatch.setattr("app.api.discovery.trials", lambda terms: ([trial], 1, "query"))
    assert client.post(route, json=body, headers=reviewer).status_code == 404
    for groups in [["A|"], ["Nigeria", "nigeria"], [], ["aa"] * 6]:
        assert client.post(route, json={**body, "settings": groups}).status_code == 422
    response = client.post(route, json=body)
    assert response.status_code == 201, response.text
    plan = response.json()
    assert plan["duplicates"] == 2 and not plan["partial"]
    assert len(plan["records"]) == 3 and "Private unrelated" not in response.text
    first, *other = plan["opportunities"]
    assert first["papers"] == ["PMID 1"] and first["trials"] == ["NCT12345678"]
    assert first["signals"] == first["aligned"] == first["papers"]
    assert next(r for r in plan["records"] if r["registration"])["country_matches"] == ["Nigeria|Nigerian"]
    assert first["score"] == 2 and all(c["score"] is None for c in other)
    path = "/api/discovery/" + pid + "/"

    def validate(report, **changes):
        return client.post(path + report["item_id"] + "/validations", headers=reviewer, json={
            "decision": "endorse", "opportunity_id": first["id"], "reference": "PMID 1",
            "rationale": "Check additional schools and local feasibility.", **changes})

    assert validate(plan).status_code == 404
    assert client.post("/api/projects/" + pid + "/members",
                       json={"username": "planner", "access": "editor"}).is_success
    assert validate(plan, reference=trial["id"]).status_code == 422
    assert validate(plan, opportunity_id=other[0]["id"]).status_code == 422
    assert validate(plan, opportunity_id="cell-99").status_code == 404
    assert validate(plan).status_code == 201
    exported = client.get("/api/projects/" + pid + "/export").json()
    assert exported["events"][-1]["actor"] == "planner"
    assert next(e["after"] for e in exported["events"] if e["action"] == "research_plan") == plan
    assert exported["items"][-1]["status"] == "missing"
    own = client.post(route, json=body, headers=reviewer).json()
    assert validate(own).status_code == 403

    def failed(*args, **kwargs):
        raise HTTPException(503, "Unavailable")

    monkeypatch.setattr("app.api.discovery.trials", failed)
    partial = client.post(route, json=body).json()
    assert partial["partial"] and all(c["score"] is None for c in partial["opportunities"])
    assert validate(partial).status_code == 422
    assert validate(partial, decision="revise").is_success
    monkeypatch.setattr("app.api.discovery.pubmed", failed)
    assert client.post(route, json=body).status_code == 503


def test_endorsed_proposal_lifecycle(client, monkeypatch):
    pid = create(client)["project"]["id"]
    author = account(client, "author", "research_reviewer")
    reviewer = account(client, "reviewer", "expert")
    reader = account(client, "reader")
    project = "/api/projects/" + pid
    for name in ("author", "reviewer", "reader"):
        assert client.post(project + "/members", json={"username": name, "access": "editor"}).is_success
    paper = {"id": "PMID 55", "title": "School attendance in Ghana among students", "doi": "10.1/test",
             "url": "https://example.org", "excluded": False, "abstract": "Further research is needed."}
    monkeypatch.setattr("app.api.discovery.pubmed", lambda *args, **kw: ([paper], 1, "query"))
    monkeypatch.setattr("app.api.discovery.trials", lambda terms: ([], 0, "query"))
    plan = client.post("/api/discovery/plans", json={"project_id": pid, "settings": ["Ghana"],
                       "keywords": "school", "populations": ["students"], "outcome": "attendance"}).json()
    path = "/api/discovery/" + pid + "/" + plan["item_id"]
    url = path + "/proposals/cell-1"
    assert client.get(url).status_code == 409
    validation = {"decision": "endorse", "reference": paper["id"], "opportunity_id": "cell-1",
                  "rationale": "The sample needs a wider geographic assessment."}
    assert client.post(path + "/validations", headers=reviewer, json=validation).is_success
    initial = client.get(url, headers=author).json()
    assert initial["sections"]["question"] == plan["opportunities"][0]["question"]
    assert client.get(url.replace(pid, create(client)["project"]["id"])).status_code == 404
    assert client.get(path + "/proposals/cell-2").status_code == 404
    draft = {"sections": initial["sections"], "version": 0, "endorsement": initial["endorsement"],
             "notes": {paper["id"]: "Compare attendance definitions and check the recruitment setting."}}
    assert client.post(url, headers=author, json={**draft, "notes": {"fake": "invented"}}).status_code == 422
    assert client.post(url, headers=author, json={**draft, "submit": True}).status_code == 422
    response = client.post(url, headers=author, json=draft)
    assert response.status_code == 201, response.text
    assert response.json()["references"][0]["title"] == paper["title"]
    assert client.post(url, headers=author, json=draft).status_code == 409
    review = {"decision": "revise", "rationale": "Specify the sampling dates and exclusion criteria.", "version": 1}
    assert client.post(url + "/reviews", headers=reviewer, json=review).status_code == 403
    draft.update(version=1, submit=True)
    for key in ("sampling", "analysis", "ethics", "instruments", "timeline", "budget"):
        draft["sections"][key] = "Detailed synthetic plan for " + key
    assert client.post(url, headers=author, json=draft).status_code == 201
    assert client.post(url + "/reviews", headers=reviewer, json=review).status_code == 409
    review["version"] = 2
    for headers in (author, reader):
        assert client.post(url + "/reviews", headers=headers, json=review).status_code == 403
    assert client.post(url + "/reviews", headers=reviewer, json=review).status_code == 201
    status = client.get(url).json()
    assert status["reviews"][0]["actor"] == "reviewer" and len(status["versions"]) == 2
    assert client.post(path + "/validations", headers=reviewer, json={**validation, "decision": "revise"}).is_success
    assert client.get(url).json()["endorsement"] is None
    assert client.post(url, headers=author, json={**draft, "version": 2}).status_code == 409
    assert client.post(url + "/reviews", headers=reviewer, json=review).status_code == 403
    assert client.post(path + "/validations", headers=reviewer, json=validation).is_success
    assert not client.get(url, headers=reviewer).json()["can_review"]
    assert client.get(project + "/export").json()["items"][-1]["status"] == "missing"


def test_map_benchmark_lifecycle(client, monkeypatch):
    project = "/api/projects/" + create(client)["project"]["id"]
    pid = project.split("/")[-1]
    first = account(client, "first", "research_reviewer")
    second = account(client, "second", "expert")
    author = account(client, "author", "expert")
    for name in ("author", "first"):
        assert client.post(project + "/members", json={"username": name, "access": "editor"}).is_success
    rows = [{"id": str(i), "title": title, "url": "https://example.org", "abstract": "", "excluded": i == 5}
            for i, title in enumerate(["Ghana students", "Ghana students", "Ghana only", "Elsewhere",
                                       "Missing detail", "Ghana students"])]
    monkeypatch.setattr("app.api.discovery.pubmed", lambda *a, **kw: (rows, 6, "query"))
    monkeypatch.setattr("app.api.discovery.trials", lambda terms: ([], 0, "query"))
    plan = client.post("/api/discovery/plans", headers=author, json={"project_id": pid, "settings": ["Ghana"],
                       "keywords": "school", "populations": ["students"], "outcome": "attendance"}).json()
    item = plan["item_id"]
    path = f"/api/discovery/{pid}/{item}/coverage"
    labels = {"0": "include", "1": "exclude", "2": "include", "3": "exclude", "4": "uncertain"}
    data = {"cell_id": "cell-1", "labels": labels, "previous": 0, "rationale": "Synthetic reference labels for testing."}

    def report():
        return client.get(project).json()["benchmarks"][item]

    assert client.post(path, json=data).status_code == 403
    assert client.post(path, headers=author, json=data).status_code == 403
    assert client.post(path, headers=second, json=data).status_code == 404
    assert client.post(project + "/members", json={"username": "second", "access": "editor"}).is_success
    assert client.post(path, headers=first, json={**data, "labels": {"0": "include"}}).status_code == 422
    assert client.post(path, headers=first, json=data).is_success
    assert report()["precision"] is None and report()["scored"] == 0
    assert client.post(path, headers=first, json=data).status_code == 409
    assert client.post(path, headers=second, json=data).is_success
    current = report()
    assert current["precision"] == current["recall"] == 0.5
    assert current["possible"] == 5 and current["scored"] == 4 and current["counts"]["uncertain"] == 1
    data["previous"] = client.get(project).json()["events"][-1]["sequence"]
    data["labels"]["2"] = "exclude"
    assert client.post(path, headers=second, json=data).is_success
    updated = client.get(project + "/export").json()
    assert updated["benchmarks"][item]["counts"]["disagreement"] == 1
    assert updated["benchmarks"][item]["scored"] == 3
    assert updated["items"][-1]["status"] == "missing"


def test_pilot_dual_review_blinding_and_third_adjudicator(client, monkeypatch):
    from app.services import pilot

    pid = create(client)["project"]["id"]
    path = "/api/pilot/" + pid
    packet = "b" * 64
    case_id = "a" * 24
    pool = {case_id: {"id": case_id, "track": "site", "domain": "neonatal", "prompt": "Nigeria",
                      "prediction": True, "first_case": True, "ref": ["PMC1"]}}
    monkeypatch.setattr(pilot, "load", lambda: (packet, {"PMC1": {}}, {"retrieval": {}}, pool))
    monkeypatch.setattr(pilot, "evidence", lambda *_: {"passages": [{"chunk": 1, "text": "Proof in the methods section."}]})
    reviewers = [account(client, name, "expert") for name in ("first", "second", "third")]
    assert client.get(path, headers=reviewers[0]).status_code == 404
    criteria = {"packet": packet, "population": "Newborns", "location": "Nigeria",
                "intervention": "phototherapy", "outcomes": "Readmission"}
    vote = {"packet": packet, "case_id": case_id, "chunk": 1, "quote": "Proof in the methods",
            "label": "site", "scope": "evaluated", "rationale": "Detailed independent assessment."}
    assert client.post(path + "/ratings", json=vote).status_code == 403
    for name, headers in zip(("first", "second", "third"), reviewers, strict=True):
        assert client.post("/api/projects/" + pid + "/members", json={"username": name, "access": "editor"}).is_success
        assert client.get(path, headers=headers).json()["queue"] == []
        assert client.post(path + "/ratings", headers=headers, json=vote).status_code == 403
        assert client.post(path + "/criteria", headers=headers, json=criteria).is_success
        assert client.post(path + "/criteria", headers=headers, json=criteria).status_code == 409

    def submit(n, **changes):
        return client.post(path + "/ratings", headers=reviewers[n], json=vote | changes)

    assert submit(0, packet="a" * 64).status_code == 409
    assert submit(0, quote="Fabricated excerpt").status_code == 422
    assert submit(0).is_success
    assert submit(0).status_code == 409
    detail = path + "?case_id=" + case_id
    blind = client.get(detail, headers=reviewers[1]).json()
    assert "decisions" not in blind["detail"] and "prediction" not in str(blind)
    assert vote["rationale"] not in client.get("/api/projects/" + pid + "/export").text
    assert submit(1, label="background").is_success
    assert submit(1, adjudicate=True).status_code == 409
    assert submit(2).status_code == 409
    assert len(client.get(detail, headers=reviewers[2]).json()["detail"]["decisions"]) == 2
    assert submit(2, adjudicate=True).is_success
    assert client.get(detail).json()["summary"]["nigeria"]["evaluated"] == 1
    assert client.get("/api/pilot/" + create(client)["project"]["id"]).json()["summary"]["nigeria"]["pending"] == 1
