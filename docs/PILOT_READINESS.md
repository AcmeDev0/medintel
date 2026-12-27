# MedIntel pilot readiness

This is a release checklist for the Phase 7 baseline. Counts below describe the inspected development installation and configured cloud project. Fresh clones do not contain the source files, databases, embeddings or model weights. Recheck the counts after every ingestion or review cycle.

## What researchers can do

1. Open Evidence Workbench with an individual key. Create a non-patient project, define the question and invite separate reviewers.
2. In Research Explorer, run a bounded topic search or map. PubMed via Europe PMC overlaps with the broader Europe PMC query. ClinicalTrials.gov supplies registrations. The three queries each sample at most 25 records. A record can describe the same cohort as another record. Review the saved search terms, unavailable sources, exclusions and duplicates.
3. Import permitted papers separately. Search metadata does not create a full-text vector library. The project owner must have permission for indexing and project sharing. Check publication status, attribution, permitted processing and data sensitivity before upload. External synthesis is optional for project papers.
4. Compare two to eight papers. Check the original text for every candidate field. Treat concern ratings as reviewer judgments, and the coverage map as a screening aid.
5. In the project dashboard, open **Validate map coverage**. Use independent assessments following the [validation protocol](RESEARCH_VALIDATION.md). These assessments measure map matching. Separately review whether an opportunity warrants investigation.
6. Open an endorsed opportunity, draft a proposal, attach supporting notes and submit a version for review. Review feedback, preserve earlier versions and export the record. Recommendations do not grant ethics approval.

## Evidence inventory at audit

| Component | Observed evidence | What this supports |
| --- | --- | --- |
| Primary-source registry | 146 distinct file hashes, about 70 MB. 126 US, 18 Nigerian and 2 international records. All files matched, 143 supported and 3 unsupported. | Candidate inventory. All 146 pending. |
| Regulatory review pilot | 17 selected, 2 held, 648 pages across the batch. | Assign the 15 unheld sources. Resolve holds separately. |
| Regulatory Chroma collection | 26 built-in demo entries, 3,072 dimensions, zero matching approved sources. | No substantive regulatory answers. |
| Local research | No persistent project indexes. Three synthetic catalogue records. | Demonstrations only. |
| Cloud research | pgvector enabled, eight private Workbench tables, zero projects, imports or project index schemas. | Database provisioning verified. No live research corpus. |

The regulatory assistant checks integrity, scope and current manifest before retrieval. Three scope checks at this baseline returned no reviewed evidence and made no model calls. Test answerable questions after expert review and indexing. Count distinct eligible sources and supported claims alongside passage counts. A high vector count by itself cannot establish quality.

## Release gates

| Owner | Required evidence before public use |
| --- | --- |
| Security owner | Verify revocation of any historical secrets with their issuer, check usage and billing, and document remediation privately. Run secret and dependency scans, permission tests and an independent security review. Check backups, exports and logs for sensitive content. |
| Regulatory lead | Assign primary and secondary reviewers from the [pilot roster](PILOT_SOURCES.md). Check each source against the publisher, effective date, supersession, local applicability and reuse rights. Record holds or rejection where needed. Rebuild the regulatory index and compare eligible and indexed sources. |
| Information specialist | Define one pilot question and search protocol, record dates, search terms and exclusions, trace duplicate cohorts, and maintain an independent list of known papers. Measure retrieval of that list separately from map accuracy. |
| Research methods lead | Run a pilot with two independent reviewers and resolve disagreements transparently. Review field extraction, missed studies, false gaps, quotations and the claims those quotations support. Set acceptance criteria before measuring a held-out sample. |
| Engineering | Exercise the deployed request path with synthetic data, including access revocation, upload cleanup, failed imports, backup restoration and rollback. Measure search latency and memory as the corpus grows. Review the cost of scanning vectors and serializing writes before adding instances. |
| Product and privacy leads | Have students, researchers and reviewers complete key tasks without coaching. Record completion, errors and misunderstandings. Check keyboard and screen-reader use, privacy notices, retention, deletion and support escalation. Keep identifiable clinical records out of this pilot. |

## Operational checks

- Run `python -m app.corpus` locally to inspect integrity, support and eligibility. Keep results inside the team until reviewed for redistribution.
- Use the administrator-only `GET /api/documents` to compare total chunks, reviewed chunks, indexed sources and eligible sources. Missing or stale metadata cannot count as reviewed. A store error leaves unavailable counts unknown.
- Use the project library inventory to check paper versions, permission references and chunk counts. The local research backend uses SQLite and the cloud backend uses PostgreSQL full-text search and pgvector. The regulatory collection remains separate.
- Follow [the deployment guide](DEPLOYMENT.md) only after authorizing hosting. Verify the private bucket, database connection, worker and web routes before inviting users. Readiness probes alone do not demonstrate research accuracy.
- Use [the security policy](../SECURITY.md) for incident handling. Review all source and model redistribution rights before publishing datasets.

Start with an invite-only research screening pilot. Keep regulatory answers restricted to reviewed scope and require a fresh release decision before wider use.
