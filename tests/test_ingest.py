"""Tests for idempotent document chunking and vectorstore synchronization."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from langchain_core.documents import Document

from app.config import settings
from app.ingest import chunk_documents, run_ingestion, sync_chunks_to_vectorstore


class _FakeCollection:
    def __init__(self) -> None:
        self.records: dict[str, tuple[str, dict]] = {}

    def get(self, include=None):
        return {"ids": list(self.records.keys())}

    def delete(self, ids: list[str]) -> None:
        for cid in ids:
            self.records.pop(cid, None)

    def count(self) -> int:
        return len(self.records)


class _FakeVectorStore:
    def __init__(self) -> None:
        self._collection = _FakeCollection()
        self.add_calls = 0

    def add_documents(self, documents: list[Document], ids: list[str] | None = None) -> None:
        self.add_calls += 1
        assert ids is not None
        for doc, cid in zip(documents, ids, strict=True):
            self._collection.records[cid] = (doc.page_content, dict(doc.metadata))


class IngestionTests(unittest.TestCase):
    def setUp(self) -> None:
        self._orig_docs = settings.DOCS_DIR
        self._orig_key = settings.GEMINI_API_KEY
        self._orig_demo = settings.ALLOW_BUILTIN_DEMO_CORPUS
        self._tmpdir = tempfile.TemporaryDirectory()

    def tearDown(self) -> None:
        settings.DOCS_DIR = self._orig_docs
        settings.GEMINI_API_KEY = self._orig_key
        settings.ALLOW_BUILTIN_DEMO_CORPUS = self._orig_demo
        self._tmpdir.cleanup()

    def test_sync_is_idempotent_and_removes_stale_chunks(self) -> None:
        doc_v1 = [
            Document(
                page_content="Regulation 1: Standalone software used with CT scanners.",
                metadata={"source": "guideline.txt", "relative_path": "guideline.txt", "doc_hash": "hash_v1", "page": 1},
            )
        ]
        chunks_v1 = chunk_documents(doc_v1)
        vs = _FakeVectorStore()

        first = sync_chunks_to_vectorstore(chunks_v1, vs)
        self.assertEqual(first["added_new_chunks"], len(chunks_v1))
        self.assertEqual(first["deleted_stale_chunks"], 0)
        self.assertEqual(first["collection_count"], len(chunks_v1))

        second = sync_chunks_to_vectorstore(chunks_v1, vs)
        self.assertEqual(second["added_new_chunks"], 0)
        self.assertEqual(second["deleted_stale_chunks"], 0)
        self.assertEqual(second["collection_count"], len(chunks_v1))
        self.assertEqual(vs.add_calls, 1)

        doc_v2 = [
            Document(
                page_content="Regulation 1 (Amended): Updated requirement text.",
                metadata={"source": "guideline.txt", "relative_path": "guideline.txt", "doc_hash": "hash_v2", "page": 1},
            )
        ]
        chunks_v2 = chunk_documents(doc_v2)
        third = sync_chunks_to_vectorstore(chunks_v2, vs)
        self.assertEqual(third["deleted_stale_chunks"], len(chunks_v1))
        self.assertEqual(third["added_new_chunks"], len(chunks_v2))
        self.assertEqual(third["collection_count"], len(chunks_v2))

    @patch("app.ingest._get_vectorstore")
    def test_run_ingestion_disables_builtin_stub_by_default(self, mock_get_vs) -> None:
        fake_vs = _FakeVectorStore()
        mock_get_vs.return_value = fake_vs

        sample = Path(self._tmpdir.name) / "primary.md"
        sample.write_text("# Primary Document\n\nClause 1 text.", encoding="utf-8")

        settings.DOCS_DIR = self._tmpdir.name
        settings.GEMINI_API_KEY = "test-key-for-mocked-ingest"
        settings.ALLOW_BUILTIN_DEMO_CORPUS = False

        with patch("app.ingest.load_registered_documents", return_value=[]):
            stats = run_ingestion()
        self.assertEqual(stats["custom_documents_found"], 1)
        self.assertEqual(stats["builtin_documents"], 0)
        self.assertEqual(stats["collection_count"], 1)

    def test_failed_replacement_keeps_existing_chunks(self) -> None:
        vs = _FakeVectorStore()
        old = chunk_documents([Document(page_content="Old evidence", metadata={"source": "old"})])
        sync_chunks_to_vectorstore(old, vs)
        replacement = chunk_documents([
            Document(page_content="Replacement evidence", metadata={"source": "new"})
        ])
        with patch.object(vs, "add_documents", side_effect=RuntimeError("provider unavailable")):
            with self.assertRaises(RuntimeError):
                sync_chunks_to_vectorstore(replacement, vs)
        self.assertIn(old[0].metadata["chunk_id"], vs._collection.records)


if __name__ == "__main__":
    unittest.main()
