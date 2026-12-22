# Corpus acquisition and expert handoff

## Pilot 01

Start with the [reviewer brief](PILOT_BRIEF.md) and the [17 selected sources](PILOT_SOURCES.md). The pilot now includes the dedicated Nigerian software registration guide. This brings the local inventory to 146 candidates. The snapshot below predates this addition.

## Live expert workflow

Sign into the workbench with a personal source expert key. The administrator provisions this role after checking qualifications. Project membership and expert privileges are independent.

1. Open **Expert source validation** and load the queue. Filter by authority, jurisdiction, title or review state. Start with the Nigerian pilot subset.
2. Open the title link to compare the publisher record with the stored copy. Inspect registered page text and compare the original document, especially tables and images. The preview displays at most 20,000 characters per page. Confirm authorship, version, applicable jurisdiction, amendments and effective date. Record page or section references, limitations and the basis for reuse.
3. Choose **Verify for indexing**, **Reject** or **Return to pending**. Verification requires all three attestations, matching file bytes, supported format and a current published or in-force status. In-force records require an effective date. Reject unusable records or keep uncertainty pending. Rationale and rights notes are required for every decision.
4. Submit and inspect the history. The server records account, timestamp, source fingerprint, status, checks and rationale. Concurrent registry changes require a refresh. A new decision supersedes the prior one while preserving history. Changed candidate metadata requires fresh review. File mismatches block retrieval.
5. After a batch, use the activation commands below with the same database, manifest and original files as the server. The revision includes the latest decisions, so changes invalidate the previous index and flag existing source mappings for review. Verification alone cannot guarantee text extraction or claim support.

The database holds the private decision history. Protect and back it up with the manifest and originals. Reviewed CSV entries from older installations still apply when there is no matching decision history. Keep new CSV records pending and restrict direct file changes. The offline queue below describes acquisition data only.

## Snapshot: 16 December 2026

The local registry contains 145 candidates: 13 NAFDAC, 3 NDPC, 1 PCN, 126 FDA and 2 WHO records. The latest phase added 121 PDFs from FDA's official catalog, selected by explicit title/topic rules. The inventory contains 142 PDFs and 3 legacy HTML files. See `corpus/coverage.json` for extraction totals, topic counts, publisher-reported status and integrity results. These are mechanical inventory counts, not an assessment of completeness or correctness. Representative covers can be spot-checked, but the entire corpus has not been visually or expertly reviewed.

**Zero documents are approved for answers.** Every record remains pending. The three legacy HTML files need replacement or rejection. Nine catalog additions (six IMDRF, two WHO and one FDA candidate) were not acquired automatically. Their official URLs remain in `corpus/catalog.json` and the local review queue. NHREC research-ethics coverage and other jurisdiction-specific gaps still need primary-source acquisition.

The expansion covers AI/ML, software and cybersecurity, computational modelling, real-world/research data, trial design/statistics, pharmaceutical methods, genomics/biomarkers and clinical research. Topic counts overlap. FDA concentration and historical/draft candidates are explicit limitations. Prioritize methodological relevance and current source versions before approving volume. These documents do not provide comprehensive computational biology, drug-discovery algorithm or pharmaceutical formulation coverage.

The current inventory has 145 distinct content hashes and 3,915 PDF pages; 3,911 pages meet the mechanical 40-character extraction threshold. All registered local files match their manifest hashes. Extraction counts may be reused from local acquisition/review reports only when document ID and SHA-256 match; file integrity is checked anew. This cache does not influence source approval.

| Research topic | Candidate documents (overlapping tags) |
|---|---:|
| AI / machine learning | 7 |
| Software / cybersecurity | 17 |
| Computational modelling | 7 |
| Research data / real-world evidence | 15 |
| Trial design / statistics | 20 |
| Pharmaceutical research methods | 25 |
| Genomics / biomarkers | 22 |
| Clinical research | 35 |

Broaden these areas with current IMDRF, WHO and other primary research-method sources after resolving the nine acquisition gaps. Keep scientific methods, consensus reporting guidance and regulatory requirements labelled distinctly. The first expert review should focus on a useful 10–20-document subset and representative questions, rather than attempting to approve the entire library at once.

## Reproduce and prepare the review

```powershell
python -m scripts.discover_guidance
python -m scripts.expand_corpus
python -m scripts.review_corpus
python -m app.corpus
```

Acquisition checks official HTTPS hosts, redirect destinations, response size, PDF structure and extractable text. It saves content-addressed originals and registers them as pending with unknown status. It does not call an LLM, create embeddings or approve a source. Run one acquisition/editor process at a time; the manifest hash check detects intervening edits but is not a cross-process lock.

Each acquisition run handles at most 30 candidates. Use `--only` with catalog IDs to process specific batches and avoid repeatedly attempting known inaccessible sources. Identical content hashes are not registered as additional documents. Different versions may still share a title: review supersession rather than counting each version as broader topic coverage.

`corpus/review_queue.json` contains source URLs, hashes, extraction flags, topics, acquisition gaps and empty expert-review fields. It is ignored by Git, as are raw PDFs and download reports. The generator refuses to overwrite populated expert notes. Preserve the completed queue separately before regenerating it. The tracked catalog and manifest let another installation reproduce acquisition, subject to publisher availability; a Git checkout alone does not contain the source texts.

Share the local source files and review queue with the designated expert through an appropriate agreed channel. Check reuse rights before redistributing publisher documents. No expert review or sharing happens automatically.

## What the expert should decide

1. Confirm the document's identity and official provenance, inspect the complete file and check that tables, footnotes and scanned pages were extracted correctly.
2. Establish publication/current status, dates, revisions, supersession and conflicts using primary evidence. The catalog's `reported_status` describes a candidate only; it never establishes legal force. Specifically compare the NAFDAC 2024 and draft-2026 candidates without assuming one replaces the other.
3. Record whether the source is binding, guidance or an international reference, and how it applies to the Nigerian product scope. FDA or WHO provenance does not make a document a Nigerian requirement.
4. Record reuse rights, reviewer identity, review date, rationale and relevant page/clause references. Prioritize Nigerian registration, data protection, clinical evidence and postmarket requirements for the pilot.
5. Reject unusable material and retain the reason. Leave uncertain sources pending; retain draft/superseded status as appropriate. Identify missing sources explicitly.

The queue is a handoff artifact, not an approval import. Record decisions in the authenticated queue. Editing a reviewed CSV row can invalidate its review. `verified` requires `reviewed_by` and `last_verified`. Use `published` for reviewed published reference material; use `in_force` only with verified legal status and `effective_date`. A source-level review does not approve individual generated interpretations or a product's evidence.

## Activate reviewed evidence and evaluate answers

```powershell
python -m app.corpus
python -m app.ingest
```

Ingestion uses the configured embedding provider and can incur provider costs. It was not run for these pending additions. Changed manifests invalidate prior indexed evidence. Only eligible, intact reviewed files are retrieved for answers.

Generated answers must use structured claims with numbered references and short excerpts. The service rejects missing references, nonexistent source numbers and quotations absent from the retrieved passage. The quote budget applies across chunks of the same document. This verifies text location, **not whether the passage supports the claim**. Human evaluation must measure claim support, jurisdiction applicability, citation/page accuracy, completeness and appropriate abstention.

Before a hosted pilot: approve a focused source subset, create expert-written representative questions and expected evidence, index the subset, run real-provider evaluation, resolve failures, and complete browser/workbench acceptance checks. Before a public service: add institutional identity management, tenant isolation, operational monitoring, backup/restore verification and a defined source-refresh process. Research publication needs a documented evaluation protocol, reproducible corpus versions and measured results; passing software tests is not regulatory validation.
