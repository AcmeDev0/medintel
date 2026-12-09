# MedIntel AI — Regulatory Decision-Support Prototype

An experimental regulatory-readiness workbench for medical devices and AI-enabled software as a medical device (SaMD), starting with the Nigerian regulatory landscape (NAFDAC, PCN, NHREC, Nigeria Data Protection Act 2023) and international reference frameworks (WHO, IMDRF, FDA, EU MDR/AI Act).

> **Status:** Early-stage engineering & research prototype undergoing security hardening, primary-source corpus ingestion, and benchmark evaluation. Outputs are decision support for qualified professionals only—not legal or regulatory advice, and never a compliance determination.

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

# 4. Add primary documents to data/documents/ and ingest (idempotent)
python -m app.ingest

# 5. Run the server
python main.py
```

Visit `http://127.0.0.1:8000` (or the configured `APP_HOST`/`APP_PORT`).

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
