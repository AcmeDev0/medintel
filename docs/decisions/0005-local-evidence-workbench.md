# ADR 0005: local evidence workbench with auditable review decisions

Status: implemented for the local pilot. Date: 2026-12-15.

## Decision

Keep FastAPI/Jinja and add a dedicated browser page without third-party scripts. Use Python's SQLite driver for persistent project, evidence, item and event records, with foreign keys, parameterized SQL, indexed project references, and a versioned schema (`PRAGMA user_version = 1`). Transactions serialize database operations for this small local workspace. No new runtime dependencies or model calls are required.

All project endpoints, including list/detail/export, require the existing admin key and a workbench rate limit. Responses are not cacheable. The browser holds the key in memory only. This is a shared administrator workspace: it does not provide separate user accounts or tenant isolation.

Profiles and evidence references are immutable for now. Evidence revisions are registered as new references. Item decisions carry an expected version to reject concurrent stale updates. Each mutation and its audit event commit together. Audit events contain the declared actor and before/after records; actor names are not authenticated individual identities, and a database administrator can still alter the database. Do not present this as a tamper-proof audit log.

Starter items are explicitly planning prompts. Source links preserve the document ID, source hash, manifest hash, locator and short excerpt as an unverified mapping proposal. No quote-match or applicability approval is inferred. Registry changes or unavailable source records flag existing mappings. A reviewed source document does not automatically create a reviewed requirement. Evidence acceptance is separate from regulatory source validation.

Exports provide a matrix (CSV) and complete review record (JSON). Formula-leading CSV cells are escaped. Evidence references are inert text; the service does not fetch arbitrary URLs or open local files.

## Consequences and next work

The local workflow can be exercised before domain-expert corpus review is available. The synthetic example starts with missing evidence and makes no clinical or compliance claims. All data is synthetic/non-patient in the intended pilot. Automated sensitive-data detection is not implemented.

Before hosted use: replace the shared key with authenticated identities and scoped access; add pagination and lifecycle/editing controls, source quote validation and expert mapping review, migrations for later schemas, production persistence and backup checks. The SQLite transactions currently serialize readers as well as writers; this is deliberate simplicity for the local pilot, not the intended deployment architecture.
