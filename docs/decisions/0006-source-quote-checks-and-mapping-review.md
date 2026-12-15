# ADR 0006: separate quote verification, source mapping review and evidence acceptance

Date: 2026-12-15. Status: implemented for the local pilot.

## Decision

Each source mapping can record an explicit one-based PDF page (text/Markdown files use page 1). Existing mappings without that field remain readable but cannot be accepted. A deterministic checker validates the current registry, saved manifest/source hashes, file integrity and supported format, then checks the excerpt on the specified page. It reads the same bytes it hashes. Unicode NFKC and whitespace normalization accommodate common extraction differences; case, punctuation and negation are preserved. No fuzzy match, embedding, LLM or network request is involved.

A matched passage proves location only. A pending, draft, superseded, future-dated or unknown-status source cannot support acceptance. Reviewer acceptance also requires a name, rationale and explicit project/jurisdiction applicability note. The complete check is repeated at submission, so a successful earlier preview is not an authorization to accept changed evidence.

Mapping decisions and their audit events are saved in one transaction using the existing item version. Evidence decisions share that version and therefore cannot silently overwrite a concurrent mapping review. Source acceptance never changes evidence acceptance or the corpus document's review state. Rejections can be recorded when a quote check fails.

The stored decision is historical. A separate effective mapping status is computed for current display and export: a changed manifest, missing/corrupt file or no-longer-eligible source invalidates a previous acceptance and requires re-review. The historical reviewer decision remains in the audit log. CSV exports use effective status and include page, reviewer and applicability note; JSON includes the complete verification result.

## Boundaries

This is workflow verification, not automated legal validation. It does not authenticate reviewer credentials or prove that the chosen excerpt supports the claimed requirement. It is not the claim-level citation verifier for generated chat answers. The current real corpus remains pending human review; synthetic fixtures exercise successful approval paths.

Extraction supports local PDF/TXT/MD only, caps source size at 20 MB, and does not perform OCR. PDFs with unavailable text, encryption, parser errors, or an invalid page cannot be approved. Parser process isolation and resource budgets beyond input file size remain prerequisites for hostile-document hosted ingestion.

The existing schema stores JSON payloads, so adding optional page and review fields is backward-compatible with schema version 1. Existing projects and their decision histories are preserved. Source corrections currently require replacement items; a dedicated mapping revision workflow is future work.
