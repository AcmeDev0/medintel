# MedIntel AI — Regulatory Decision-Support Prototype

An experimental regulatory-readiness workbench for medical devices and AI-enabled software as a medical device (SaMD), starting with the Nigerian regulatory landscape (NAFDAC, PCN, NHREC, Nigeria Data Protection Act 2023) and international reference frameworks (WHO, IMDRF, FDA, EU MDR/AI Act).

> **Status:** Early-stage engineering & research prototype undergoing security hardening, primary-source corpus ingestion, and benchmark evaluation. Outputs are decision support for qualified professionals only—not legal or regulatory advice, and never a compliance determination.

The first pilot targets **health-AI startups and research labs**. See the [project assessment and delivery plan](docs/PROJECT_REVIEW_AND_DELIVERY_PLAN.md) for implemented capabilities, release blockers, the evidence-workbench design and research milestones.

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

`corpus/manifest.csv` records source URLs and hashes; raw files are excluded from Git. Paths are relative to `CORPUS_ROOT`. Inspect the original source and confirm content, currency, status, jurisdiction and reuse permissions before changing a row to `review_status=verified`; record `reviewed_by` and `last_verified`. Use `published` for published reference/guidance material and `in_force` only when its legal status and `effective_date` have been verified. Draft, superseded, future-dated and unknown-status sources are excluded from answers.

Run `python -m app.corpus` to check file integrity, then `python -m app.ingest` to rebuild the index. Ingestion makes embedding-provider calls. A manifest change invalidates prior indexed evidence until re-indexing. Unregistered files in `data/documents/` remain unreviewed and are excluded from answers. Do not approve a file solely to make the demo answer.

For containers, mount approved raw files and a writable persistent index; configure `CORPUS_ROOT`, `CORPUS_MANIFEST` and `CHROMA_PERSIST_DIR` accordingly. The image includes only the manifest, not the downloaded texts. `/health` is liveness, not evidence-readiness or launch approval.

## Development Checks

```bash
ruff check app tests main.py
pytest -v
```

## Security & Privacy Notes
- Corpus write endpoints (`POST /api/documents/upload`, `POST /api/documents/reindex`) fail closed when `ADMIN_API_KEY` is unset and require `X-API-Key` or `Authorization: Bearer <token>`.
- Never commit `.env` or real API keys. Pre-commit and CI run `gitleaks`.
- Never upload or enter real patient data.

## Tech Stack
- **Backend**: Python + FastAPI
- **AI / Retrieval**: Google Gemini API + LangChain + ChromaDB
- **Frontend**: Jinja2 + Vanilla JS + DOMPurify + Bootstrap

## License
License file pending (see repository configuration).
