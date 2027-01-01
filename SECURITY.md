# Security policy

## Phase 15 verification

The Phase 15 audit of the existing Python environment reported 117 advisories across 14 packages. An isolated install of the revised runtime and development requirements reported 13 across two packages. The scanner listed no fixed versions for the remaining ChromaDB 1.5.9 and orjson 3.13.0 findings. This comparison is environment-specific. It does not establish reachability, production exposure or independent clearance. Recheck a fresh install and review these findings before promoting the Python backend. Existing installations need an upgrade to receive the dependency changes.

Run `python -m pip check`, `pip-audit` in the target environment and `npm audit --prefix infra/regulatory-agent --omit=dev`. Run `node infra/regulatory-agent/security.test.mjs` without network credentials for the chat consent, request and response checks. Run `python -m pytest` using disposable data and a disposable PostgreSQL service for the cloud workflow. Never use a live database for that test. Scope an independent security assessment separately.

## Reporting

Report suspected vulnerabilities privately through GitHub's **Security → Report a vulnerability** when enabled, or contact the repository owner through a private channel. Do not file public issues with credentials, sensitive project information or patient data. Include the affected revision, impact and a minimal reproduction using synthetic data.

Treat a committed key as compromised. Revoke it at the issuer, review usage and billing, issue a replacement, update secret stores and confirm the old key is disabled. Removing a file from the current tree cannot invalidate a credential. Coordinate history changes and clone cleanup with maintainers using [GitHub's guidance](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository).

Use synthetic or public research data only. Avoid patient identifiers, private clinical records and material lacking sharing permissions. Project history retains citations, excerpts and decisions after withdrawal. Restrict backups and exports accordingly. Use individual, revocable access keys and keep administrative keys out of frontend deployments. Review hosting permissions and third-party AI settings before enabling real workspaces.
