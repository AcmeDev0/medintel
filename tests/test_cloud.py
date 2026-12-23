import os
import secrets

import httpx
import pytest
from fastapi.testclient import TestClient

from app import imports, postgres, workbench
from app.config import Settings, settings
from app.main import app
from scripts.migrate_cloud import transfer


def test_fail_closed():
    config = Settings(_env_file=None, APP_ENV="production", ADMIN_API_KEY="",
                      ALLOWED_ORIGINS="https://example.org", DATABASE_URL="", QUEUE_IMPORTS=False)
    with pytest.raises(RuntimeError):
        config.check_runtime()
    config.ADMIN_API_KEY = secrets.token_urlsafe(32)
    config.check_runtime()
    config.ALLOWED_ORIGINS = "*"
    with pytest.raises(RuntimeError):
        config.check_runtime()
    config.ALLOWED_ORIGINS = "https://example.org"
    config.DATABASE_URL = "postgresql://localhost/app"
    with pytest.raises(RuntimeError):
        config.check_runtime()


@pytest.mark.skipif(not os.getenv("TEST_POSTGRES_URL"), reason="Requires disposable PostgreSQL")
def test_cloud_workflow(monkeypatch, tmp_path):
    source = tmp_path / "local.sqlite3"
    monkeypatch.setattr(settings, "WORKBENCH_DB", str(source))
    key = secrets.token_urlsafe(32)
    monkeypatch.setattr(settings, "ADMIN_API_KEY", key)
    with workbench.database() as db:
        db.execute("INSERT INTO accounts VALUES (?,?,?)", ("disabled", None, "researcher"))
    monkeypatch.setattr(settings, "DATABASE_URL", os.environ["TEST_POSTGRES_URL"])
    postgres.migrate()
    transfer(source)
    with pytest.raises(ValueError):
        transfer(source)
    with postgres.database() as db:
        assert db.execute("SELECT username FROM accounts").fetchone()[0] == "disabled"
        vector = db.execute("SELECT 1 FROM pg_extension WHERE extname='vector'").fetchone()
    with TestClient(app, headers={"X-API-Key": key}) as client:
        response = client.post("/api/projects", json=dict(
            name="Cloud test", intended_use="Synthetic integration", clinical_role="Synthetic",
            users="Test users", population="Synthetic", owner="Tester", product_version="1"))
        assert response.status_code == 201, response.text
        pid = response.json()["id"]
        assert client.get("/api/projects/" + pid).json()["items"]
        assert client.get("/api/projects/" + pid + "/export").is_success
        assert client.get("/ready").status_code == (200 if vector else 503)
        from scripts import import_worker

        staged = {}

        def store(method, job, content=None):
            if method == "POST":
                staged[job] = content
            elif method == "DELETE":
                del staged[job]
            else:
                return staged[job]

        class Index:
            def ingest(self, paper_id, raw, *_):
                assert raw == b"Sample document"
                return {"id": paper_id}

        monkeypatch.setattr(imports, "ensure_private_bucket", lambda: None)
        monkeypatch.setattr(imports, "storage", store)
        monkeypatch.setattr(import_worker, "library", lambda *_: Index())
        monkeypatch.setattr(settings, "QUEUE_IMPORTS", True)
        route = "/api/discovery/fulltext/" + pid
        fields = {"paper_id": "abc", "title": "Sample", "rights": "Synthetic",
                  "url": "https://example.org", "permitted": "on"}
        response = client.post(route + "/documents", data=fields,
                               files={"file": ("a.txt", b"Sample document")})
        job = response.json()["job"]
        assert job in staged
        assert import_worker.process()
        assert not staged and not import_worker.process()
        result = client.get(route + "/imports/" + job).json()
        assert result == {"status": "complete", "result": {"id": "abc"}}
        if vector:
            from app.services.cloud_index import CloudIndex

            class Model:
                name = "test"

                def split(self, text):
                    yield text

                def encode(self, texts):
                    return [[1, 0] for _ in texts]

            index = CloudIndex(pid, Model())
            result = index.ingest("abc", b"Health planning", ".txt", {"title": "Research"})
            hit = index.search("health")[0]
            assert hit["vector_rank"] == hit["lexical_rank"] == 1
            assert not CloudIndex("another", Model()).inventory()
            index.withdraw("abc", result["sha256"])
            assert not index.inventory()


def test_private_staging(monkeypatch):
    calls = []

    def request(client, method, url, **kwargs):
        calls.append(method)
        if method == "POST":
            assert kwargs["json"]["public"] is False
        data = {"id": settings.STORAGE_BUCKET, "public": len(calls) > 3}
        return httpx.Response(404 if len(calls) == 1 else 200, request=httpx.Request(method, url), json=data)

    monkeypatch.setattr(settings, "SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setattr(settings, "STORAGE_KEY", secrets.token_urlsafe(32))
    monkeypatch.setattr(httpx.Client, "request", request)
    imports.ensure_private_bucket()
    assert calls == ["GET", "POST", "GET"]
    with pytest.raises(RuntimeError, match="private staging"):
        imports.ensure_private_bucket()
