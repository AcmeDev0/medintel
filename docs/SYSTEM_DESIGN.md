# MedIntel system design and delivery sequence

The first user is a Nigerian health-AI team preparing an evidence pack for a qualified reviewer. The longer-term goal is to bring local health research into that same review. A cross-disciplinary innovation marketplace would serve a different audience and remains outside this design.

## Target architecture

Solid connections describe the local design including the research pilot below. Dashed connections show planned integrations. The reviewed retrieval path needs approved inputs before it can answer.

```mermaid
flowchart TB
  Team[Researcher and reviewer] --> UI[Browser]
  UI --> API[FastAPI]
  UI --> ID[Personal keys and project membership]
  ID --> API
  ID -.-> SSO[Institutional sign-in]
  subgraph Guidance
    G[Official documents] --> M[Manifest and integrity checks]
    M --> R[Named expert review and decision history]
    R --> I[Eligible passages]
    I --> V[(Chroma)]
    I --> Q[Page and quote check]
  end
  API --> Ask[Ask with eligibility filters]
  Ask --> V
  V --> AI[External model]
  AI --> C[Citation checks or abstention]
  C --> UI
  subgraph Research
    N[University or NERD] -.-> P[Permissions and ingestion jobs]
    P -.-> L[Local research collection]
    L --> D[Search and coverage map]
    D -.-> A[Study appraisal and reviewed synthesis]
  end
  API --> D
  D --> B[Background references]
  API --> W[Workbench]
  Q --> W
  B --> W
  W --> DB[(SQLite projects and audit history)]
  DB --> X[CSV matrix and JSON record]
  DB -.-> SQL[(Hosted database with tenant isolation)]
  SQL -.-> Ops[Backups and restore drills]
  API -.-> Mon[Monitoring and cost controls]
  C -.-> Eval[Expert evaluation and release review]
```

## Existing baseline

The source registry checks hashes, review states and dates. Ingestion embeds eligible passages with an external provider. Ask filters by source version, topic and jurisdiction and checks cited excerpts. The workbench saves versioned references, decisions, mapping reviews and audit events. It detects stale writes and exports CSV and JSON. A matching quotation establishes location only. The inspected manifest contains 145 pending records and zero verified records.

## Implementation order and acceptance checks

| Stage | Work and owner | Evidence needed to advance |
|---|---|---|
| Local pilot | Engineering withdraws unverified checklists and adds a separate research catalogue, coverage view and item references. | Synthetic tests show access control, traceable exports, stale selection rejection and unchanged review states. |
| Source readiness | Domain reviewers select one Nigerian use case. Follow the [review guide](CORPUS_REVIEW_GUIDE.md), check rights, dates, clauses and applicability, then rebuild the index. | Each proposed requirement has a dated expert decision or remains explicitly unknown. |
| Answer quality | Two reviewers independently label roughly 50 questions including unknowns and jurisdiction mismatches. Adjudicate differences, freeze held-out cases and compare manual search, basic retrieval and gated answers. | Report unsupported claims, missed evidence, incorrect abstentions, review time and cost. Agree thresholds before running. Retain model, prompt, corpus and case versions. |
| Pilot evaluation | A lab prepares one pack using its usual process and one comparable pack with MedIntel. An independent reviewer scores completeness and checks each cited claim. | Record errors and preparation time, then repeat with another team before generalising. |
| Institutional collection | Obtain written scope for storage, display, derived metadata, exports, provider processing and withdrawal. Start with one department and topic. Curators label study site separately from institution, deduplicate and compare extracted fields with originals. | Report coverage, missing fields, field accuracy and review disagreements. Resolve withdrawal and retention procedures before importing restricted material. |
| Shared hosting | Engineering adds institutional sign-in, membership checks on every read, write and export, authenticated actors, migrations, encrypted storage, quotas and redacted monitoring. Stage index versions and switch only after validation. | Deny cross-project access in integration tests, restore backups in isolation, rehearse rollback and verify browser flows before inviting external teams. |
| Wider research | Pilot an authorised repository adapter with stable IDs, incremental sync and withdrawals. Separate abstract reports from full-text appraisal. Require expert assessment of study design, bias and limitations before synthesis. | Audit retrieved claims and map coverage with partner institutions before extending to other regions. |
| Publication | Maintainers choose a code licence, review history for secrets, confirm any required rotations and check redistribution permissions. | Reproduce the build from a clean checkout with synthetic data. Publish only cleared material. |

## Review boundaries

```mermaid
sequenceDiagram
  participant U as Researcher
  participant S as Study catalogue
  participant W as Workbench
  participant R as Reviewer
  U->>S: Filter records by topic or study site
  S-->>U: Coverage in this collection and record versions
  U->>W: Select study, review item and rationale
  W->>S: Reload permitted record and check version
  alt Record changed or missing
    W-->>U: Refresh selection
  else Current
    W->>W: Append background snapshot to history
    W-->>R: Show study context and outstanding evidence
    R->>W: Record separate evidence decision
    W-->>U: Export matrix and decision history
  end
```

For example, a team can cite a thesis about power interruptions while requesting a test report for its own device. The item stays missing until the team supplies evidence and records a decision. A blank region in the collection may reflect missing deposits or incomplete metadata. No national estimate follows from it.

The [delivery plan](PROJECT_REVIEW_AND_DELIVERY_PLAN.md) preserves the original assessment and experimental design. Its dated counts and task lists are historical.
