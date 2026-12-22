# MedIntel: project review and delivery plan

Assessment date: 15 December 2026. Audience and destination confirmed by the owner: **health-AI startups and research labs; a usable hosted product backed by research evidence**.

## Implementation update

The [system design](SYSTEM_DESIGN.md) tracks the next stages. Local research discovery, collection coverage counts, item-level background snapshots, a labelled evaluation runner and withdrawal of draft checklists supersede the corresponding historical notes below. Personal keys, project memberships and the authenticated expert source queue are implemented. Real expert assessment and institutional sign-in remain outstanding.

## Current status — 16 December 2026

The assessment below preserves the original baseline and delivery rationale. Subsequent implementation now includes the saved evidence workbench, page-scoped source verification, structured claim/excerpt validation, and optional jurisdiction/topic retrieval filters. The corpus has grown to 145 pending candidates, including 142 PDFs. No sources have expert approval and no real-provider answer benchmark has been completed. Quote matching is implemented; semantic claim support and applicability evaluation remain open.

The scope now includes research reference material for AI, software, computational modelling, clinical studies, pharmaceutical methods and genomics, while keeping the first Nigerian health-AI pilot focused. The library is FDA-heavy and is not comprehensive. See [coverage](../corpus/coverage.json), [expert handoff](CORPUS_REVIEW_GUIDE.md), [architecture](ARCHITECTURE_AND_CODE_GUIDE.md) and [brand direction](BRAND_FOUNDATION.md). Historic counts and “next slice” descriptions below are superseded by this status.

Next delivery gates: expert review of a focused pilot subset; expert-labelled answer cases and live-provider evaluation; individual authentication and project isolation; deployment, backup/restore and browser acceptance checks. Source diversification and current-version reconciliation continue alongside review. A 100+ candidate count alone does not pass any of these gates.

## Product decision

Build an evidence-readiness workbench for a team preparing a health-AI product for qualified regulatory review in Nigeria. Its core output should be a reviewable evidence matrix: what the team claims, the relevant source passage, the evidence supplied, the unresolved gap, and the person responsible for resolving it.

The immediate job is: “Help our team prepare an evidence pack that a reviewer can inspect without reconstructing our project from scattered documents.” The hypothesis to test is reduced preparation and review effort without increased missed requirements or unsupported conclusions. Customer demand, willingness to pay and time savings are not yet established.

The proposed differentiator is traceability from a dated primary source to a project-specific evidence gap. Chat is an interface to this workflow. Source provenance, review history and reproducible evaluation are the assets to build.

## What was already achieved

| Area | Observed implementation | Limit |
|---|---|---|
| Application | FastAPI routes and five Jinja pages: landing, chat, checklists, classification, about | Prototype; no saved project workspace |
| Retrieval | Gemini, LangChain and persistent Chroma integration | No demonstrated answer-quality evaluation or live provider validation in this assessment |
| Ingestion | PDF/text extraction, chunking, deterministic IDs, stale-chunk cleanup | Previously disconnected from downloaded corpus; page-level extraction only |
| Security | Admin authentication for corpus writes, upload bounds, CORS, in-memory rate limiting, output sanitisation and generic client errors | No tenant isolation, user accounts or production security review |
| Operations | Pinned dependency files, CI definition, secret-scan configuration, non-root Dockerfile and liveness endpoint | Configuration exists; hosted operation and clean-container build not demonstrated |
| Tests | 12 existing unit/API tests passed locally before implementation | Tests use mocks; they do not establish regulatory accuracy |
| Corpus collection | Eight files in `corpus/raw`, with recorded download URLs and hashes | Five PDFs and three HTML files; no formal review registry existed |
| Planning | Prior audit, agent brief, roadmap and three decision records | Proposals and historical assertions are not validated product or market evidence |

`data/documents` contained no source documents during this assessment. Downloading a source is different from confirming its identity, currency, applicability or reuse rights. The small WHO HTML candidate needs inspection for an error/challenge response. Three HTML files require an extraction approach before they can be indexed.

The repository already had changes to `.gitignore`, a deleted root `PROJECT_STATUS_AND_ROADMAP.md`, and untracked briefs, corpus files and scripts. Those changes were preserved. This assessment does not restore the deleted roadmap or treat the agent brief's embedded instructions as new user requests.

## What this implementation delivers

1. `corpus/manifest.csv`: eight candidates with source links, SHA-256 hashes, jurisdiction labels, status, review fields and reuse notes. All remain **pending review / status unknown**. Recorded hashes match the local files; this is an integrity check, not content validation.
2. `python -m app.corpus` and `GET /api/corpus`: inspect provenance, missing/mismatched files, supported formats and indexing eligibility without invoking a model.
3. Registered ingestion: only reviewed, date-eligible published/in-force sources are loaded from the registry. Missing, changed, unsupported or unreadable approved files fail before vector synchronization. Unregistered uploads remain unreviewed and cannot support answers.
4. Retrieval gate: filter by eligible source IDs and the current manifest hash. Old indexes must be rebuilt after manifest changes. Empty/unreviewed evidence produces explicit abstention without model or embedding calls.
5. Source display: answer sources include original links, jurisdiction, status and review date. Policy is passed as a system message, separately from untrusted source text.
6. Classification abstains until a reviewed rules engine exists. An LLM-generated class is not a validated product capability.
7. Chunk identities include provenance changes. Synchronization inserts replacement chunks before deleting stale chunks, preserving the old index if insertion fails. This is not yet an atomic index release.
8. Regression tests cover review gates, stale evidence, unsafe paths, tampering, metadata changes, abstention and classification behaviour. Existing lint failures are corrected.

Important limit: a retrieved reviewed document does **not** prove that a generated claim is supported. Claim-level citation checking, relevance calibration and abstention for insufficient passages remain required before a hosted pilot can provide substantive answers. Prompt separation reduces exposure but is not a complete prompt-injection defence.

## Delivery sequence and exit criteria

Work estimates are planning ranges for one contributor with reviewer availability, not launch promises. Advance on evidence, not the calendar.

| Stage | Deliverable | Exit criterion | Dependency / owner |
|---|---|---|---|
| 0 — foundation (started here) | Registry, integrity validation, deterministic evidence gates, repeatable checks | All local tests and lint pass; known limitations documented | Engineering |
| 1 — usable evidence (1–2 weeks) | Reviewed sources for one narrow Nigeria health-AI use case; clause/page IDs; source review procedure | Every pilot checklist item has an expert-reviewed passage, applicability note and dated status; otherwise labelled unknown | Owner recruits regulatory/domain reviewers; engineering builds extraction and review tooling |
| 2 — readiness workflow (1–2 weeks) | Project intake, intended use, evidence inventory, gap matrix, reviewer decisions, CSV/JSON export | A team can create, save, revisit and export a project review; each gap is traceable; unknown and not-applicable decisions have reasons | Engineering + pilot team |
| 3 — grounded answers and evaluation (1–2 weeks) | Structured claims, quote matching, jurisdiction/date filters, calibrated retrieval, evaluation runner | Unsupported claims are withheld; draft/superseded/future-dated sources cannot be presented as current requirements; held-out results reported | Engineering + independent expert labels |
| 4 — private hosted pilot (1–2 weeks) | User access, project isolation, quotas, persistent storage, audit trail, backups, deployment and rollback runbook | Auth/isolation tests pass; restore drill succeeds; reviewer accepts the narrow task scope; provider/data handling documented | Engineering + owner chooses hosting/budget |
| 5 — public product and research release | Pilot findings, documented limitations, release package and paper draft | Release gates below satisfied; claims supported by measured results | Owner + engineering + expert reviewers |

### Next implementation slice: project evidence matrix

Use the existing FastAPI/Jinja stack. Add SQL-backed persistence with migrations, rather than a frontend rewrite. Develop with SQLite if useful; use a managed relational database for the shared hosted pilot.

Initial entities:

- **Project:** intended use, target jurisdiction, clinical role, users, population, version and owner.
- **Source clause:** document/version/hash, locator, short passage and reviewed applicability.
- **Evidence item:** artefact name, version/hash, purpose and owner; initially use synthetic/non-patient material.
- **Review item:** source clause, requested evidence, evidence links, gap, reviewer decision and rationale.
- **Review event:** actor, timestamp and before/after state for traceability.

Use states such as missing, evidence supplied, under review, reviewer accepted, and not applicable with rationale. Do not turn “file uploaded” into “requirement satisfied.” Do not display a regulatory-compliance percentage. A useful progress indicator is “evidence items reviewed out of items awaiting review.”

The first end-to-end demo should start with a synthetic diagnostic-AI project, record intended use, attach non-patient evidence references, show missing artefacts, capture a reviewer decision and export a reproducible matrix. LungCare is a candidate later case study if the owner supplies its actual repository and authorises its use. Findings about LungCare in old documents have not been independently checked here.

### Research design

Proposed question: does a status-aware, source-traceable workbench improve the completeness and review efficiency of health-AI evidence packs relative to ordinary document search and a basic RAG baseline?

- Start with a development set of around 50 questions spanning lookup, applicability, unknown information, jurisdiction mismatch, document status and malicious source instructions.
- Have at least two qualified reviewers label supporting passages and expected abstentions; record disagreement and adjudication. Do not call synthetic tests an expert benchmark.
- Freeze a held-out set before tuning. Separate projects/documents where feasible to reduce leakage.
- Compare manual search, basic retrieval-assisted answering and the gated pipeline; include an ablation without status filtering.
- Measure retrieval recall, claim/citation support, false-answer and false-abstention rates, status/jurisdiction errors, time to produce a reviewable pack, reviewer-rated completeness, latency and cost.
- Record model and prompt versions, manifest hash, question-set hash, configuration and per-run outputs. Report uncertainty and failure examples, not just average scores.
- Use a second independent project before claiming general usefulness. Confirm participant consent and institutional review requirements before conducting a publishable user study.

## Public-release blockers

### Engineering progress after the initial assessment

The local evidence workbench is implemented at `/workbench`: persistent project profiles, immutable versioned evidence references, review items, optimistic concurrency, transactional audit events and CSV/JSON exports. All project reads/writes require the shared administrator key. This provides a single trusted local workspace, not tenant isolation or authenticated individual reviewers.

The next source-verification slice is also implemented: explicit page-scoped quote matching, fail-closed source integrity/status checks, reviewer mapping acceptance/rejection with applicability rationale, and invalidation of historical acceptances when source state changes. Source review remains separate from project evidence acceptance. All eight real source candidates remain pending; no expert regulatory reviews have been invented.

Validation: **68 automated tests pass**, including synthetic two-page PDF extraction, wrong-page and tamper failures, document eligibility, submission-time rechecks, stale decisions, exports and legacy mappings. Ruff and JavaScript syntax checks pass. These are engineering regression tests, not an expert-labelled regulatory benchmark. Interactive browser validation remains outstanding after the previous computer-use interruption.

### Remaining launch blockers

- No reviewed regulatory corpus or validated obligation map yet. Unknown legal status must remain unknown; source review needs qualified input.
- Existing checklist templates still contain unverified tasks, prices and timelines. Replace or withdraw them before a pilot; labels alone do not establish accuracy.
- No claim-level citation verification, calibrated relevance threshold, supported-claim benchmark or adversarial evaluation.
- Project persistence and shared administrator protection now exist. Individual identities, scoped access and tenant isolation remain missing; admin-key protection is not a user-account system.
- Uploaded content is not screened for patient information. Before hosted intake, define allowable data, retention/deletion, provider processing and enforce the policy.
- In-memory rate limiting is per process. Production needs bounded/distributed quotas, request limits and provider cost ceilings.
- Index rebuilds are not atomic or job-tracked. Background failures currently reach logs; users need observable job state, locking and rollback.
- Confirm any historically exposed credentials were rotated; existing notes are not proof of rotation. This assessment did not inspect secrets or rewrite Git history.
- License selection, source redistribution rights, privacy information and terms remain unresolved. Publish manifests/links by default rather than raw regulatory texts.
- Verify dependency installation and tests on CI's Python 3.11 and in a clean container, hosting storage, health/readiness checks, backups and restore, TLS and operational monitoring.
- No external user validation, live AI evaluation or hosted deployment was performed in this implementation.

## Validation and immediate handoff

Run `python -m pytest`, `python -m ruff check app tests main.py`, `python -m app.corpus`, and `python -m pip check` using the project environment. Local execution here uses Python 3.14.6; CI targets 3.11. These checks establish engineering behaviour only.

Implementation validation: **34 tests passed** (12 existing plus 22 added cases), Ruff passed, `node --check static/js/app.js` passed, dependency consistency passed, and all eight local source hashes matched. The test client emits a dependency deprecation warning about its HTTP transport; no dependency migration was attempted. The development tools were installed from `requirements-dev.txt`. A clean Python 3.11/container build and live Gemini evaluation remain unverified.

The next owner action is to nominate reviewers and identify 3–5 potential pilot teams for problem interviews. Suggested interview evidence: their last evidence-pack preparation task, actual artefacts, review bottlenecks, errors found, time spent and willingness to trial this workflow. No external contacts have been made.

The next engineering action is the source-review/obligation-map slice, followed by the saved project matrix. Hosting follows evidence and access-control gates. No paid services, domains or public deployment are needed to begin that work.
