# MedIntel — Evidence Workspace for Health Innovation

An experimental regulatory-readiness workbench for medical devices and AI-enabled software as a medical device (SaMD), starting with the Nigerian regulatory landscape (NAFDAC, PCN, NHREC, Nigeria Data Protection Act 2023) and international reference frameworks (WHO, IMDRF, FDA, EU MDR/AI Act).

> **Status:** Early-stage engineering & research prototype undergoing security hardening, primary-source corpus ingestion, and benchmark evaluation. Outputs are decision support for qualified professionals only—not legal or regulatory advice, and never a compliance determination.

The first pilot targets **health-AI startups and research labs**. See the [project assessment and delivery plan](docs/PROJECT_REVIEW_AND_DELIVERY_PLAN.md) for implemented capabilities, release blockers, the evidence-workbench design and research milestones.

**From sources to evidence.** The broader library now includes health AI, device software, computational modelling, clinical research and pharmaceutical research methods. This extends source coverage while preserving the Nigerian evidence-readiness pilot. Start studying the implementation with the [architecture and code guide](docs/ARCHITECTURE_AND_CODE_GUIDE.md), including system diagrams, then the [working brand foundation](docs/BRAND_FOUNDATION.md).

[Review a regulatory source](https://app.medintel.dev/review) · [Coordinator dashboard and evidence updates](docs/phase18.md) · [Study instructions](docs/phase17.md)

[Independent routing study and Nigerian source review queue](docs/routing-validation.md) · No independent accuracy estimate is available.

## Phase 16 · Workspace search and case management

Search 10,000 indexed papers in the cloud workspace. The original 2,800 have passage-level coverage. Another 7,200 have one selected passage and vector each. Open the [implementation guide](docs/phase16.md) for PDF assessment, private cases, release checks and the review feedback process.

## Phase 15 · Library and validation

The [research library](docs/phase15-library.md) has 25,000 unique records. The local restoration workflow supplies the full sections for the 7,200-paper supplement. The remaining 15,000 are citation records. The [regulatory benchmark](docs/phase15-validation.md) separates regression tests from independent reviewer scoring. [Propose a public source](contributions/README.md) or see the [security policy](SECURITY.md).

## Phase 14 · Business beta

[MedIntel](https://medintel.dev/) separates [research discovery](https://medintel.dev/library) from [manufacturing support](https://medintel.dev/regulatory.html). Use the [business guide](docs/PHASE14.md) for team access, professional verification, consultation booking, voluntary pilot enrolment and consultations. See [account setup](docs/authentication.md) for verified email and Google sign-in.

## Phase 13 · Nigerian manufacturer workspace

[Open the dashboard](https://app.medintel.dev/workspace#manufacturer) for company profiles, agency checklists, encrypted PDF copies, correspondence drafts, inspection follow-up, renewal reminders and independent route review. The [guide](docs/PHASE13.md) explains the seven agencies, source monitoring, privacy and beta limitations. Confirm applicability and file through official channels.

## Phase 12 · Research and manufacturing beta

[Explore 5,000 papers](https://medintel.dev/) across nine fields. The 2,800 full-text papers support workspace search and 2,200 additional records support discovery. [Plan a Nigerian product registration](https://medintel.dev/regulatory.html) or read the [webinar guide and evaluation plan](docs/PHASE12.md). Specialist validation is pending.

## Phase 11 · Public research beta

[Explore 2,800 papers](https://medintel.dev/) and the [regulatory source register](https://medintel.dev/regulatory.html). See the [beta guide](docs/PHASE11.md) and [evaluation protocol](docs/PHASE11_MANUSCRIPT.md). Independent validation is pending.

## Phase 10I · Public researcher dashboard

[Open the researcher workspace](https://app.medintel.dev/workspace) to manage projects, search persistent vectors, ask follow-ups, compare topic and setting coverage and prepare citation-linked drafts. Read the [operating guide](docs/phase10i.md) for access, privacy, deployment and research limitations. Expert pilot accounts remain separate.

## Phase 10 · Expert evaluation

Open [the local evaluation dashboard](http://127.0.0.1:8000/research#pilot) for the Nigeria neonatal phototherapy pilot. The [review guide](docs/PILOT_REVIEW.md) covers packet generation, reviewer setup, study location and citation checks, and paired keyword and hybrid evaluation. The [100 questions](corpus/pilot-questions.txt) are draft prompts for expert review. Scientific validation is pending.

## African research coverage and the full-text library

The [original evaluation collection](docs/AFRICAN_RESEARCH.md) has 2,500 open-access papers across neonatal care, diagnostic AI, biomedical devices, digital health and maternal and child health. In Research Explorer, open **African research coverage** to compare subregions, see country mentions in methods and prepare a local coverage review. The five domains have equal quotas. Domain mix, language and archive selection limit what counts can establish.

[Phase 8](docs/PHASE8.md) documents the original 500-paper pilot. The repository contains metadata and rebuild tools. Keep downloaded papers, vectors and reviewer worksheets local. Independent study-site and scientific review is pending.

## Local full-text search

Install the requirements, then run `python -m scripts.setup_research_model` once from the repository root. This downloads and verifies MiniLM weights. Open **Research Explorer → Project full text**, choose an existing project, and expand **Indexed papers**. Owners can import a permitted PDF, Markdown or text document or enter an open-access PMCID. Search works locally without a Gemini key. See the [operating guide](docs/RESEARCH_EXPLORER.md) for permissions, backups and limitations.

## Two workspaces

Open [Research Explorer](docs/RESEARCH_EXPLORER.md) at `/research` to compare literature and trial records. Select a project to send a search for appraisal in Evidence Workbench at `/workbench`. The research reviewer role can appraise searches in joined projects without source registry privileges.

## Expert review pilot 01

The current registry contains 146 candidates, including the dedicated NAFDAC SaMD guideline. Open **Expert source validation** with an expert key to see the 17 selected records. See the [reviewer brief and invitation](docs/PILOT_BRIEF.md) and [source register](docs/PILOT_SOURCES.md). The selection is pinned to specific document hashes. Two records are held for clarification. All decisions remain human work.

## Phase 7 research dashboard and validation

Read the [pilot readiness assessment](docs/PILOT_READINESS.md) for the evidence inventory, walkthrough and public release checks.

Start at the homepage for a guided route to project setup, literature search and proposal review. Open a Workbench project to filter research opportunities, check proposal status or **Validate map coverage**. The coverage benchmark uses independent reviewer judgements on the sampled publications. Read the [validation protocol](docs/RESEARCH_VALIDATION.md) before interpreting any scores.

## Phase 6 deployment and open source

The cloud path uses a static Vercel frontend, a Render API and worker, PostgreSQL with pgvector, and private Supabase upload staging. SQLite remains the local default. Read the [deployment and migration guide](docs/DEPLOYMENT.md) before provisioning or moving any data.

Project code is available under the [Apache License 2.0](LICENSE). See [contribution instructions](CONTRIBUTING.md) and the [security policy](SECURITY.md). Third-party documents, models and datasets retain their own terms.

## Phase 5 proposal assistant

Open **Evidence Workbench → Inspect plan and proposals** and expand an independently endorsed opportunity. Choose **Open proposal assistant** to develop a cited proposal, save drafts, submit a version for expert review and download the text. See the [proposal workflow](docs/RESEARCH_EXPLORER.md#proposal-assistant).

**Hosting note.** Host the API and worker separately from the Vercel UI. The regulatory index still requires a persistent disk. [Vercel Functions storage guidance](https://vercel.com/docs/functions/runtimes) explains the limits of instance-local files. Keep credentials, project databases and raw source documents outside Git.

## Phase 4 research planning

Open **Research Explorer → Map research gaps and plan a study**. Search across PubMed via Europe PMC, the broader Europe PMC collection and ClinicalTrials.gov, then inspect the coverage map and ranked follow-up questions. A different project reviewer can assess individual opportunities in Evidence Workbench. See the [research planning guide](docs/RESEARCH_EXPLORER.md#research-planning).

## Phase 3 study comparison

In **Research Explorer → Project full text → Compare studies and assess evidence**, choose 2–8 papers. Inspect candidate excerpts and potential gaps, record reviewer grades and export the comparison. See the [screening rubric and workflow](docs/RESEARCH_EXPLORER.md#study-comparison).

## Local research pilot

See the [full system design and implementation sequence](docs/SYSTEM_DESIGN.md) for the architecture, review flow and pending work. The old checklist endpoints now withhold all placeholder workflows pending expert review.

Open the workbench, start a synthetic example and choose **Local research → Browse studies**. Search for `Imaging Oyo` to narrow the coverage table to one fictional study. Choose an item, enter a recorder and rationale and select **Attach as background**. Expand the reference in the matrix or export CSV/JSON. The item still needs its own evidence. Links are historical snapshots and remain in the audit record even after collection replacement.

The [example collection](app/example_research.json) defines the JSON format. For a permitted local pilot, set `RESEARCH_COLLECTION=./data/research.json` in the local environment and restart. Use unique IDs and URLs, record the actual study site (or “Unknown”), omit unavailable abstracts, and set the synthetic flag accurately. The collection is limited to 500 records and 5 MB. All workspace members receive the whole collection for browser filtering. Only use material cleared for that display and permanent metadata export. Permission fields are curator declarations. Abstract text is excluded from the automatic snapshot. The catalogue never enters Ask or the embedding service.

### Evaluate reviewed answers

Create a private JSON array in `data/cases.json`. Each entry needs a unique ID, question, reviewer, expected abstention and expected document IDs. Optional fields are `topic` and `jurisdiction`. Example format for a synthetic abstention case follows.

```json
[{"id":"demo","question":"What is the fee for a fictional device?","reviewer":"Synthetic example","expect_abstention":true,"expected_documents":[]}]
```

For answerable questions supply the actual supporting manifest IDs and set `expect_abstention` to false. Run `python -m scripts.evaluate_answers data/cases.json data/run-01.json` from the checkout. Eligible sources can trigger paid provider calls. Use cleared questions only. The report saves full answers, document differences, timing, version hashes and abstention errors. A reviewer must still check each claim against the cited passage. Keep reports private.

## Quick Start (Linux / macOS / Windows)

```bash
# 1. Create and activate a virtual environment
python -m venv .venv
# Windows (PowerShell): .venv\Scripts\Activate.ps1
# Linux/macOS:          source .venv/bin/activate

# 2. Install pinned dependencies
pip install -r requirements.txt
# For tests & linting:
pip install -r requirements-dev.txt

# 3. Configure environment variables
cp .env.example .env   # On Windows cmd: copy .env.example .env
# Edit .env and set GEMINI_API_KEY and a strong random ADMIN_API_KEY

# 4. Inspect the source registry (offline; no model calls)
python -m app.corpus
# Review and register primary sources in corpus/manifest.csv before ingestion.
# All bundled candidate records start pending; downloads are not verified evidence.
python -m app.ingest

# 5. Run the server
python main.py
```

Visit `http://127.0.0.1:8000` (or the configured `APP_HOST`/`APP_PORT`).

`GET /api/corpus` reports source provenance, integrity and review state. Chat abstains without model calls when no eligible reviewed sources exist. Classification currently abstains pending reviewed classification rules and a validated rules engine.

## Source review and indexing

The 16 December 2026 local inventory contains **145 pending candidates** (142 PDFs and 3 legacy HTML files), including 121 PDFs added in the latest research-library expansion. None is approved yet. See the [coverage snapshot](corpus/coverage.json) and [corpus review guide](docs/CORPUS_REVIEW_GUIDE.md) for coverage gaps, expert handoff and activation steps. `python -m scripts.discover_guidance` selects candidates from the official FDA catalog; `python -m scripts.expand_corpus --limit 30` acquires a bounded batch; `python -m scripts.review_corpus` prepares the ignored local expert-review queue and aggregate coverage snapshot. Raw documents and expert notes are not included in Git.

Chat supports optional exact `jurisdiction` and `topic` filters, also available in its browser controls. An empty selection searches all eligible sources; an unmatched selection abstains. Filtering sources is not a determination of legal applicability. This expansion is FDA-heavy and includes draft and historical candidates: title selection and PDF extraction are not expert curation or evidence of current applicability.

Generated answers require structured claims with numbered sources and excerpts matched against retrieved passages. Invalid citations cause abstention. This checks quotation existence, not semantic support or regulatory applicability; qualified review and a measured answer benchmark remain necessary.

`corpus/manifest.csv` records source URLs and hashes; raw files are excluded from Git. Paths are relative to `CORPUS_ROOT`. Keep new CSV entries pending. The authenticated workflow stores source decisions separately in SQLite. Pre-existing verified CSV rows remain trusted inputs, so limit filesystem write access to maintainers. Use `published` for published reference/guidance material and `in_force` only when its legal status and `effective_date` have been verified. Draft, superseded, future-dated and unknown-status sources are excluded from answers.

Run `python -m app.corpus` to check file integrity, then `python -m app.ingest` to rebuild the index. Ingestion makes embedding-provider calls. A manifest change invalidates prior indexed evidence until re-indexing. Unregistered files in `data/documents/` remain unreviewed and are excluded from answers. Do not approve a file solely to make the demo answer.

For containers, mount approved raw files and a writable persistent index; configure `CORPUS_ROOT`, `CORPUS_MANIFEST` and `CHROMA_PERSIST_DIR` accordingly. The image includes only the manifest, not the downloaded texts. `/health` is liveness, not evidence-readiness or launch approval.

## Evidence workbench

Open `/workbench` with your individual access key. Lock or reload to clear the active credential. Each named user sees only projects they own or have joined. The source library and permitted research catalogue remain installation-wide.

### Set up accounts and sharing

1. Stop the old server and back up the database before upgrading. If the old administrator key was shared, replace it with a private random `ADMIN_API_KEY` before inviting users. Restart the service.
2. Sign in with the administrator key and expand **Manage individual access**. Enter a permanent username using 3–50 lowercase letters, digits, underscores or hyphens, starting with a letter. Choose **Researcher**, **Research reviewer** or, after independently checking qualifications, **Source expert**. Select **Apply account change**. Copy the displayed key once, deliver it privately and clear it. The database stores only its digest.
3. Use **Disable access** to revoke a key or **Replace key or reactivate** to issue a replacement for the same person. Keys have no automatic expiry. Replacement preserves project access and the account role. Never recycle an account for someone else. Administrators can reset credentials and are trusted operators.
4. Sign in with a personal key to create private projects. Under **Project access**, owners grant editing and export access or remove a named member. Editors can record project decisions. Only owners manage access. The project profile's owner label is descriptive and cannot grant access.
5. Existing projects migrate to `legacy-admin`. The administrator can assign each to a personal account using **Assign legacy project and give up access**. This removes the administrator's membership and reloads the workbench. Existing project records and declared audit names remain intact.
6. Source experts use **Expert source validation** independently of project membership. Follow the [review procedure](docs/CORPUS_REVIEW_GUIDE.md). The API accepts personal keys via `X-API-Key` or bearer authentication. Use HTTPS outside loopback. Never put keys in URLs.

### Prepare a project

1. Create a project with its intended use, clinical role, users, population, owner and version, or start the synthetic example.
2. Register non-patient evidence references with document versions and optional SHA-256 hashes. References are stored as text, never fetched or uploaded.
3. Link references to review items and record a reviewer name and rationale. Acceptance requires evidence; not-applicable decisions require a rationale. Named accounts use their authenticated username. Legacy administrator entries retain declared names.
4. Add optional source mapping proposals using a corpus document, explicit PDF page number (text files use page 1), clause label and an excerpt of at most 25 words.
5. Select **Check & review source**. The service checks file integrity and looks for the excerpt on that page, normalizing Unicode and whitespace only. Acceptance is blocked unless the exact excerpt matches and the source document is currently eligible in the reviewed registry. A reviewer must separately record applicability to this project/jurisdiction and a rationale. Rejection is available even when verification fails.
6. Export a CSV matrix or a JSON review record including the audit history and source snapshots. CSV formula-like cells are escaped for spreadsheet use. Changed source manifests or lost eligibility flag accepted mappings as needing re-review while retaining historical decisions.

Quote matching establishes text location only, not legal applicability or entailment. Source approval is separate from project acceptance. Rebuild the index after registry decisions. PDFs must contain extractable text; encrypted, unsupported, over-20-MB or unreadable sources fail closed. For old mappings without an explicit page or mappings whose source changed, add a replacement review item and record why the previous mapping is rejected.

The six starter prompts are engineering planning aids, not a verified regulatory checklist. Project profiles and evidence references are immutable in this slice: create a new project for a changed product scope and a new evidence reference for each revision. Review decisions can be revised with history retained; stale writes return HTTP 409.

Records live in `WORKBENCH_DB` (default `data/workbench.sqlite3`, ignored by Git). First workbench access transactionally upgrades version 1 to version 2, including accounts, membership and source decisions. For a local backup, stop the application and copy the database to a protected location; restore while stopped. The container's existing `/app/data` volume covers the default database. A production deployment still requires institutional identity controls, tenant boundaries, a backup/restore drill and data-handling controls.

## Development checks

```bash
ruff check app tests main.py
pytest -v
```

## Security & Privacy Notes
- The administrator-only inventory at `GET /api/documents` separates total chunks from current reviewed chunks. Index coverage alone does not establish answer quality.
- Corpus write endpoints (`POST /api/documents/upload`, `POST /api/documents/reindex`) fail closed when `ADMIN_API_KEY` is unset and require `X-API-Key` or `Authorization: Bearer <token>`.
- Never commit `.env` or real API keys. Pre-commit and CI run `gitleaks`.
- Never upload or enter real patient data.

## Pilot and staging

The [public research beta](https://medintel.dev/) supports discovery and comparison across 2,750 papers. Read the [deployment and data boundaries](docs/phase10g.md) before operating the beta.

See the [closed expert review](review_portal/README.md) and [Azure student staging guide](docs/phase10f.md).

## Tech Stack
- **Backend**: Python + FastAPI
- **AI / Retrieval**: Google Gemini API + LangChain + ChromaDB
- **Frontend**: Jinja2 + Vanilla JS + DOMPurify + Bootstrap

## License
[Apache License 2.0](LICENSE). See [account provider setup](docs/authentication.md). Paystack is optional and unused by the standard workspace.
