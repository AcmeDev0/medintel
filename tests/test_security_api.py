"""Security, auth, CORS, upload validation, rate-limit, and error-handling API tests."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.security import rate_limiter


class SecurityAPITests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app, raise_server_exceptions=False)
        rate_limiter.reset()
        self._orig_admin_key = settings.ADMIN_API_KEY
        self._orig_docs_dir = settings.DOCS_DIR
        self._orig_max_bytes = settings.MAX_UPLOAD_FILE_BYTES
        self._orig_max_files = settings.MAX_UPLOAD_FILES
        self._orig_rl_enabled = settings.RATE_LIMIT_ENABLED
        self._orig_rl_chat = settings.RATE_LIMIT_CHAT_PER_MINUTE
        self._tmpdir = tempfile.TemporaryDirectory()
        settings.DOCS_DIR = self._tmpdir.name

    def tearDown(self) -> None:
        settings.ADMIN_API_KEY = self._orig_admin_key
        settings.DOCS_DIR = self._orig_docs_dir
        settings.MAX_UPLOAD_FILE_BYTES = self._orig_max_bytes
        settings.MAX_UPLOAD_FILES = self._orig_max_files
        settings.RATE_LIMIT_ENABLED = self._orig_rl_enabled
        settings.RATE_LIMIT_CHAT_PER_MINUTE = self._orig_rl_chat
        rate_limiter.reset()
        self._tmpdir.cleanup()

    def test_health_and_security_headers(self) -> None:
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["status"], "healthy")
        self.assertEqual(res.headers.get("x-content-type-options"), "nosniff")
        self.assertEqual(res.headers.get("x-frame-options"), "DENY")

    def test_cors_restricts_untrusted_origin(self) -> None:
        bad = self.client.get("/health", headers={"Origin": "https://evil.example"})
        self.assertIsNone(bad.headers.get("access-control-allow-origin"))

        good = self.client.get("/health", headers={"Origin": "http://localhost:8000"})
        self.assertEqual(good.headers.get("access-control-allow-origin"), "http://localhost:8000")
        self.assertNotEqual(good.headers.get("access-control-allow-credentials"), "true")

    def test_write_endpoints_fail_closed_when_admin_key_unset(self) -> None:
        settings.ADMIN_API_KEY = ""
        res = self.client.post("/api/documents/reindex")
        self.assertEqual(res.status_code, 503)

        settings.ADMIN_API_KEY = "your_admin_api_key_here"
        res2 = self.client.post("/api/documents/reindex", headers={"X-API-Key": "your_admin_api_key_here"})
        self.assertEqual(res2.status_code, 503)

    def test_write_endpoints_reject_invalid_auth(self) -> None:
        settings.ADMIN_API_KEY = "test-admin-secret-key"
        res_missing = self.client.post("/api/documents/reindex")
        self.assertEqual(res_missing.status_code, 401)

        res_wrong = self.client.post("/api/documents/reindex", headers={"X-API-Key": "wrong-key"})
        self.assertEqual(res_wrong.status_code, 401)

    @patch("app.api.documents._execute_ingestion")
    def test_reindex_accepts_bearer_or_api_key(self, mock_ingest) -> None:
        settings.ADMIN_API_KEY = "test-admin-secret-key"

        r1 = self.client.post("/api/documents/reindex", headers={"X-API-Key": "test-admin-secret-key"})
        self.assertEqual(r1.status_code, 200)

        r2 = self.client.post(
            "/api/documents/reindex",
            headers={"Authorization": "Bearer test-admin-secret-key"},
        )
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(mock_ingest.call_count, 2)

    @patch("app.api.documents._execute_ingestion")
    def test_upload_validation_and_sanitization(self, mock_ingest) -> None:
        settings.ADMIN_API_KEY = "test-admin-secret-key"
        headers = {"X-API-Key": "test-admin-secret-key"}

        # Unsupported extension
        bad_ext = self.client.post(
            "/api/documents/upload",
            headers=headers,
            files=[("files", ("payload.exe", b"MZ", "application/octet-stream"))],
        )
        self.assertEqual(bad_ext.status_code, 400)

        # Fake PDF without %PDF- header
        bad_pdf = self.client.post(
            "/api/documents/upload",
            headers=headers,
            files=[("files", ("fake.pdf", b"not a pdf", "application/pdf"))],
        )
        self.assertEqual(bad_pdf.status_code, 400)

        # Oversized file
        settings.MAX_UPLOAD_FILE_BYTES = 16
        too_big = self.client.post(
            "/api/documents/upload",
            headers=headers,
            files=[("files", ("note.txt", b"x" * 32, "text/plain"))],
        )
        self.assertEqual(too_big.status_code, 413)
        settings.MAX_UPLOAD_FILE_BYTES = 1024 * 1024

        # Too many files
        settings.MAX_UPLOAD_FILES = 1
        too_many = self.client.post(
            "/api/documents/upload",
            headers=headers,
            files=[
                ("files", ("a.txt", b"hello", "text/plain")),
                ("files", ("b.txt", b"world", "text/plain")),
            ],
        )
        self.assertEqual(too_many.status_code, 400)
        settings.MAX_UPLOAD_FILES = 5

        # Valid upload with path traversal filename gets sanitized to basename
        ok = self.client.post(
            "/api/documents/upload",
            headers=headers,
            files=[("files", ("../../guideline.pdf", b"%PDF-1.4\n%ok", "application/pdf"))],
        )
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.json()["uploaded_files"], ["guideline.pdf"])
        self.assertTrue((Path(self._tmpdir.name) / "guideline.pdf").is_file())
        self.assertEqual(mock_ingest.call_count, 1)

    @patch("app.api.chat.rag_engine.query", new_callable=AsyncMock)
    def test_chat_hides_raw_exceptions_and_enforces_rate_limit(self, mock_query) -> None:
        mock_query.side_effect = RuntimeError("internal secret traceback token=abc123")
        res = self.client.post("/api/chat", json={"message": "What rules apply to SaMD?"})
        self.assertEqual(res.status_code, 500)
        self.assertNotIn("token=abc123", res.text)
        self.assertNotIn("RuntimeError", res.text)

        mock_query.side_effect = None
        mock_query.return_value = {"answer": "No info", "sources": [], "query": "test"}

        rate_limiter.reset()
        settings.RATE_LIMIT_ENABLED = True
        settings.RATE_LIMIT_CHAT_PER_MINUTE = 2
        self.assertEqual(self.client.post("/api/chat", json={"message": "Query one"}).status_code, 200)
        self.assertEqual(self.client.post("/api/chat", json={"message": "Query two"}).status_code, 200)
        limited = self.client.post("/api/chat", json={"message": "Query three"})
        self.assertEqual(limited.status_code, 429)
        self.assertIn("retry-after", limited.headers)

    @patch("app.api.classify.rag_engine.classify_device", new_callable=AsyncMock)
    def test_classify_hides_raw_exceptions(self, mock_classify) -> None:
        mock_classify.side_effect = ValueError("sensitive backend detail")
        res = self.client.post(
            "/api/classify",
            json={"description": "Standalone software for chest X-ray nodule triage."},
        )
        self.assertEqual(res.status_code, 500)
        self.assertNotIn("sensitive backend detail", res.text)

    def test_checklists_mark_unverified_status(self) -> None:
        res = self.client.get("/api/checklists")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["checklists"], [])
        self.assertEqual(res.json()["status"], "pending_expert_review")
        self.assertEqual(self.client.get("/api/checklists/nafdac-drug-registration").status_code, 404)

    def test_html_pages_include_dompurify_and_honest_copy(self) -> None:
        for route in ("/", "/chat", "/checklists", "/classify", "/about"):
            res = self.client.get(route)
            self.assertEqual(res.status_code, 200)
            self.assertNotIn("refuses to hallucinate", res.text.lower())

        chat_html = self.client.get("/chat").text
        classify_html = self.client.get("/classify").text
        self.assertIn("dompurify", chat_html.lower())
        self.assertIn("dompurify", classify_html.lower())


if __name__ == "__main__":
    unittest.main()


def test_inventory_requires_admin_and_excludes_stale_chunks(registered_source, monkeypatch, tmp_path):
    from app.corpus import registry
    from app.services.rag_engine import rag_engine

    monkeypatch.setattr(settings, "ADMIN_API_KEY", "test-admin-secret-key")
    monkeypatch.setattr(settings, "DOCS_DIR", str(tmp_path))
    monkeypatch.setattr(settings, "WORKBENCH_DB", str(tmp_path / "test.db"))
    version = registry()[1]
    with TestClient(app) as client, patch.object(rag_engine, "_get_vectorstore") as store:
        assert client.get("/api/documents").status_code == 401
        store.assert_not_called()
        collection = store.return_value._collection
        collection.count.return_value = 3
        collection.get.return_value = {"metadatas": [
            {"source": "Built-in demo"}, {"manifest_hash": "old", "doc_id": "example"},
            {"manifest_hash": version, "doc_id": "other"}]}
        headers = {"X-API-Key": "test-admin-secret-key"}
        result = client.get("/api/documents", headers=headers).json()
        assert "documents_directory" not in result
        stats = result["vector_store_stats"]
        assert stats["total_chunks"] == 3 and stats["reviewed_chunks"] == 0
        assert stats["status"] == "incomplete_index"
        collection.get.return_value["metadatas"][0] = {"manifest_hash": version, "doc_id": "example"}
        current = client.get("/api/documents", headers=headers).json()["vector_store_stats"]
        assert current["indexed_sources"] == current["reviewed_chunks"] == 1
        assert current["status"] == "indexed"
