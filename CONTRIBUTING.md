# Contributing to MedIntel

Use Python 3.11 and a fresh virtual environment. Install `pip install -r requirements.txt -r requirements-dev.txt`. Copy the example environment locally and use only disposable development secrets. Run `uvicorn app.main:app --reload`.

1. Open a focused branch and describe the research or review workflow affected.
2. Use synthetic examples. Keep keys, patient data, database files, model weights and third-party papers out of commits.
3. Run `ruff check app scripts tests main.py`, `python -m pytest`, and `node --check` on changed JavaScript. For cloud changes see [deployment](docs/DEPLOYMENT.md).
4. Add regression tests for project boundaries, provenance, review history and error handling as relevant. Run `gitleaks git --staged --redact` before committing.
5. Describe verification and limitations in the pull request. Report sensitive findings privately under [the security policy](SECURITY.md).

Contribute only work you have the right to distribute under the [Apache License 2.0](LICENSE). Source approvals and expert judgments remain independent of code review.

## Propose evidence or corrections

Use the [public metadata process](contributions/README.md) for source nominations and the [regulatory evaluation protocol](docs/phase15-validation.md) for synthetic benchmark cases. Run `python scripts/check_proposals.py` and `node scripts/regulatory_benchmark.mjs` locally. Never include private score sheets, submitted documents or participant details in a pull request.

## Nigerian and African regulation and health research

See [the contributor guide](docs/regulatory-agent.md) for source review, jurisdiction tests, open-access catalogue additions and the Google ADK agent.
