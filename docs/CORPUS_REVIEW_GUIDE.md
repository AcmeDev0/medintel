# Corpus acquisition and expert handoff

## Snapshot: 15 December 2026

The local registry contains 24 candidates, up from 8: 13 NAFDAC, 3 NDPC, 1 PCN, 5 FDA and 2 WHO records. The 16 additions are PDF downloads from official hosts. The inventory contains 21 PDFs and 3 legacy HTML files; PDF extraction counted 739 pages, of which 737 have at least 40 extracted characters. These are mechanical inventory counts, not an assessment of completeness or correctness. One registration cover was visually checked; the entire corpus has not been visually or expertly reviewed.

**Zero documents are approved for answers.** Every record remains pending. The three legacy HTML files need replacement or rejection. Eight curated additions (six IMDRF and two WHO PDFs) could not be acquired automatically because of access failures/timeouts. Their official URLs remain in `corpus/catalog.json` and the local review queue. NHREC research-ethics coverage and other jurisdiction-specific gaps still need primary-source acquisition.

## Reproduce and prepare the review

```powershell
python -m scripts.expand_corpus
python -m scripts.review_corpus
python -m app.corpus
```

Acquisition checks official HTTPS hosts, redirect destinations, response size, PDF structure and extractable text. It saves content-addressed originals and registers them as pending with unknown status. It does not call an LLM, create embeddings or approve a source. Run one acquisition/editor process at a time; the manifest hash check detects intervening edits but is not a cross-process lock.

`corpus/review_queue.json` contains source URLs, hashes, extraction flags, topics, acquisition gaps and empty expert-review fields. It is ignored by Git, as are raw PDFs and download reports. The generator refuses to overwrite populated expert notes. Preserve the completed queue separately before regenerating it. The tracked catalog and manifest let another installation reproduce acquisition, subject to publisher availability; a Git checkout alone does not contain the source texts.

Share the local source files and review queue with the designated expert through an appropriate agreed channel. Check reuse rights before redistributing publisher documents. No expert review or sharing happens automatically.

## What the expert should decide

1. Confirm the document's identity and official provenance, inspect the complete file and check that tables, footnotes and scanned pages were extracted correctly.
2. Establish publication/current status, dates, revisions, supersession and conflicts using primary evidence. The catalog's `reported_status` describes a candidate only; it never establishes legal force. Specifically compare the NAFDAC 2024 and draft-2026 candidates without assuming one replaces the other.
3. Record whether the source is binding, guidance or an international reference, and how it applies to the Nigerian product scope. FDA or WHO provenance does not make a document a Nigerian requirement.
4. Record reuse rights, reviewer identity, review date, rationale and relevant page/clause references. Prioritize Nigerian registration, data protection, clinical evidence and postmarket requirements for the pilot.
5. Reject unusable material and retain the reason. Leave uncertain sources pending; retain draft/superseded status as appropriate. Identify missing sources explicitly.

The queue is a handoff artifact, not an approval import. After expert sign-off, an authorized maintainer reconciles the review into `corpus/manifest.csv`, retaining the completed review record. `verified` requires `reviewed_by` and `last_verified`. Use `published` for reviewed published reference material; use `in_force` only with verified legal status and `effective_date`. A source-level review does not approve individual generated interpretations or a product's evidence.

## Activate reviewed evidence and evaluate answers

```powershell
python -m app.corpus
python -m app.ingest
```

Ingestion uses the configured embedding provider and can incur provider costs. It was not run for these pending additions. Changed manifests invalidate prior indexed evidence. Only eligible, intact reviewed files are retrieved for answers.

Generated answers must use structured claims with numbered references and short excerpts. The service rejects missing references, nonexistent source numbers and quotations absent from the retrieved passage. The quote budget applies across chunks of the same document. This verifies text location, **not whether the passage supports the claim**. Human evaluation must measure claim support, jurisdiction applicability, citation/page accuracy, completeness and appropriate abstention.

Before a hosted pilot: approve a focused source subset, create expert-written representative questions and expected evidence, index the subset, run real-provider evaluation, resolve failures, and complete browser/workbench acceptance checks. Before a public service: add individual authenticated identities, tenant isolation, operational monitoring, backup/restore verification and a defined source-refresh process. Research publication needs a documented evaluation protocol, reproducible corpus versions and measured results; passing software tests is not regulatory validation.
