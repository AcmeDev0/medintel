# ADR 0002: Idempotent Ingestion and Gated Built-In Stub Corpus

- **Date:** 2026-12-09
- **Status:** Accepted

## Context
`app/ingest.py` previously called `vectorstore.add_documents(batch)` with no IDs, duplicating every chunk on each re-index, and unconditionally injected hand-written unverified text tagged as `"MedIntel Built-in Knowledge Base"` with invented page numbers.

## Decision
1. **Deterministic chunk IDs & differential sync:** Each chunk gets a SHA-256 ID derived from its relative source path, file byte hash (`doc_hash`), page number, chunk position, and chunk text hash. `sync_chunks_to_vectorstore` deletes stale IDs absent from the current document set and embeds only newly introduced chunk IDs.
2. **Gate the built-in stub behind `ALLOW_BUILTIN_DEMO_CORPUS` (default `False`):** Hand-written stub text is excluded by default and tagged `status="unverified_demo_stub"` when explicitly enabled for smoke testing.

## Consequences
- Re-running `python -m app.ingest` produces the exact same chunk count and skips re-embedding unchanged chunks.
- Until Step 2 populates `corpus/manifest.csv` and `corpus/raw/` with primary documents, the index starts empty unless documents are explicitly provided in `DOCS_DIR` or demo mode is enabled.
