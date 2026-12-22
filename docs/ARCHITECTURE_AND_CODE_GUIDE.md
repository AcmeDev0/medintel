# MedIntel: architecture and code study guide

MedIntel connects a reviewed source library to a project's evidence and review history. The broader research library supports the original readiness workbench; it does not turn every scientific paper or foreign guidance document into a Nigerian requirement.

## Read the code in this order
b
| File | Question it answers | What to study |
|---|---|---|
| `main.py`, `app/main.py` | How does the application start? | Uvicorn, route registration, middleware and templates |
| `app/config.py` | Where are settings defined? | Environment configuration; never share `.env` |
| `app/corpus.py` | Which sources may be used? | Pydantic schema, review policy, path confinement and SHA-256 checks |
| `scripts/discover_guidance.py` | How are candidate sources found? | Publisher feed, transparent topic matching; selection is not approval |
| `scripts/expand_corpus.py` | How are originals acquired? | HTTPS allowlist, redirects, size limits, PDF checks, duplicate content and pending registration |
| `scripts/review_corpus.py` | What does the expert receive? | Integrity flags, review fields and protection of existing review notes |
| `app/ingest.py` | How do documents become searchable? | Page extraction, reviewed metadata, overlapping chunks and deterministic IDs |
| `app/services/rag_engine.py` | How is an answer produced? | Eligibility and scope filters, retrieval, model prompt and abstention |
| `app/services/cited_answers.py` | How are invented references rejected? | Structured output validation and exact normalized excerpt matching |
| `app/source_verification.py` | Does a mapping quote exist on that page? | File identity, page locator and text normalization |
| `app/workbench.py` | How are project decisions preserved? | Immutable evidence references, transactions, version conflicts and audit events |
| `app/api/projects.py` | How does the browser access projects? | Personal keys, membership checks, HTTP errors and CSV/JSON exports |
| `static/js/workbench.js`, `static/js/app.js` | How does the UI communicate? | Fetch requests, rendering, source numbers and session state |
| `tests/` | What behaviour is demonstrated? | Synthetic fixtures, failure cases and mocked provider calls |

## System connections

```mermaid
flowchart TD
    A[Official publisher catalogs] --> B[Candidate discovery and bounded download]
    B --> C[Local originals and manifest: pending]
    C --> D[Expert source review]
    D --> E[Eligible intact source versions]
    E --> F[Page extraction and text chunks]
    F --> G[Embedding provider]
    G --> H[(Chroma passage index)]
    U[Browser question and optional scope] --> API[FastAPI chat route]
    API --> R[Current manifest and scope checks]
    R --> H
    H --> L[Gemini drafts structured claims]
    L --> V[Reference and excerpt validator]
    V --> OUT[Referenced answer or abstention]
    OUT --> U
    P[Project and evidence references] --> W[Workbench API and review rules]
    E --> Q[Page-scoped source verification]
    Q --> W
    W --> DB[(SQLite decisions and audit)]
    DB --> X[CSV evidence matrix and JSON history]
```

The expert review step is human work and is not yet completed for this corpus. The diagram describes the implemented connections and the required human dependency, not a claim that the full production workflow has been validated.

## Follow one question

1. The browser submits a question to `POST /api/chat`, optionally selecting a source jurisdiction and topic.
2. The API validates input and applies a request limit. The engine reads current source records and checks review eligibility, dates and file integrity.
3. The engine selects eligible document IDs within the requested scope. With no eligible IDs, it returns an explanation without calling the model or embeddings provider.
4. Chroma retrieves passages filtered by those IDs and the manifest hash. A changed manifest makes old chunks ineligible until re-indexing.
5. Gemini receives the question and retrieved text as untrusted data, under a separate system policy, and returns JSON claims with references.
6. The validator rejects malformed output, unknown source numbers, absent quotations or excessive excerpts. The application renders references itself.
7. Passing this check means quotations were located. Whether they justify the claims must be measured using expert-labelled cases. Exact jurisdiction filters restrict sources; they do not establish applicability.

## Two different review decisions

```mermaid
flowchart LR
    S[Source file] --> SR[Source review: identity, status, dates, rights]
    SR --> EL[Eligible for retrieval]
    E[Project evidence reference] --> PR[Project review: adequacy and applicability]
    EL --> Q[Page and quotation check]
    Q --> PR
    PR --> AR[Recorded decision and audit history]
```

An expert can approve a source while rejecting a project's evidence. Conversely, a useful engineering artefact does not establish that an unreviewed source is legally applicable. Keeping these decisions separate is central to the design.

## Storage and trust boundaries

| Location | Contains | Git policy |
|---|---|---|
| `corpus/catalog.json` | Candidate titles, publisher URLs and topic labels | Tracked |
| `corpus/manifest.csv` | Source versions, fingerprints and review metadata | Tracked; no patient data |
| `corpus/raw/` | Downloaded publisher files | Ignored; rights reviewed separately |
| `corpus/review_queue.json` | Local expert handoff and notes | Ignored |
| `data/chroma_db/` | Derived passage index | Ignored |
| `data/workbench.sqlite3` | Project evidence references and review history | Ignored |
| `.env` | Local credentials and deployment settings | Ignored; never paste into documentation |

The language model is an external service. Approved passage text and questions are sent to the configured provider when answering; embedding also uses a provider. The local workbench does not require model calls. No real patient data belongs in this prototype.

## Design choices and limits

- A single Python service keeps the pilot understandable and avoids premature distributed infrastructure.
- Explicit source states allow a large candidate library without granting it authority automatically.
- Content fingerprints detect file changes; they do not establish authenticity or scientific quality.
- SQLite stores individual key digests, project memberships and expert decisions. Project isolation is enforced by the application. The library is shared across this installation.
- `app/accounts.py` binds the authenticated username to the request. `app/workbench.py` checks membership in each project transaction. `app/api/reviews.py` restricts source decisions to experts, and `app/corpus.py` combines those decisions with the acquisition manifest for indexing, retrieval and mapping verification.
- Source excerpts make answers inspectable; they do not establish clinical safety, regulatory compliance or scientific validity.
- Current acquisition is bounded and resumable by catalog IDs. Source monitoring, atomic index releases and robust distributed job control remain future work.
- Broader corpus coverage does not mean every topic is answer-ready. Expert-approved coverage and measured answer quality are the release gates.

## Suggested learning exercise

Run the synthetic tests, then follow `test_pending_registry_needs_no_embedding_or_model` into the retrieval engine. Next follow a valid cited-answer test into the validator. Finally follow a source mapping review test into the workbench transaction. These demonstrate why each boundary exists without requiring API credentials or approving real sources.
