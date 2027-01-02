# Coordinating the evidence review

[Coordinator sign-in](https://app.medintel.dev/review?coordinator) · [Public source reviews](https://app.medintel.dev/review) · [Weekly document checks](https://github.com/AcmeDev0/medintel/actions/workflows/guidance-watch.yml)

## Panel workflow

1. Ask experts to open the public link, sign in, expand **Reviewer assignments** and request verification. They can download an assessment without signing in. The coordinator cannot vote. The separate phototherapy study keeps its existing pilot access.
2. In **Credential checks**, verify professional identity, specialty, credentials, declared interests and independence outside MedIntel. Record a stable internal person reference for each person. Reuse the same reference if someone applies with another account so the duplicate check blocks them. Do not enter identity documents, licence scans or health details. Verification expires after 180 days. Revocation removes affected panels and public notes.
3. Select a source, two different reviewers and a third adjudicator. Prefer assignment before review. Reviewers see assigned sources first when they return. Arrange outreach privately. MedIntel sends no invitations. Unassigned comments remain outside the decision. Refresh to retrieve current counts. The coordinator sees individual opinions only once the panel resolves the source.
4. Disagreement or uncertainty requires a fresh adjudicator decision after both initial votes. An early volunteer assessment by the adjudicator needs withdrawal and resubmission. Changing a panel removes its public note. Never replace reviewers to obtain a preferred outcome.
5. Only a current outcome allows a coordinator to publish a source-specific clarification. Confirm the original edition, applicability, evidence anchor and publication wording. Write an independent, non-identifying explanation. The planner displays it for matching sources and jurisdictions on subsequent questions. No private reviews are sent to an LLM. Corrections to the routing rules still need code review, testing and a new study version. No past answers are rewritten.
6. Withdraw a clarification if a document changes or a concern is raised. Notes expire after 90 days. Withdrawing a panel opinion clears its note. A lapsed credential suppresses release. Reviewers may leave the pool or withdraw opinions separately.

## Source versions

The original 16 Nigerian sources stay frozen. Nine additional file fingerprints cover PCN and reference regulators in Ghana, South Africa and Tanzania. Five further Nigerian URLs in beta/monitor.json initially have no baseline. Do not approve unreachable documents. Hash agreement alone says nothing about the content, effective status or superseding guidance.

Run `python -m scripts.watch_guidance` or use the scheduled GitHub workflow. It checks the allowlisted URLs every Monday at 06:21 UTC, with a manual trigger. Download the guidance-watch artifact. Changed bytes fail the check. Missing files, unrecognised web pages and absent baselines generate warnings. A coordinator must investigate and suspend affected clarifications. The monitor cannot edit production. To adopt an edition, verify the original authority and scope, create a new immutable source ID with matching digest in a database migration and public register, retest the routing and assign fresh independent reviewers. Never reuse votes across editions.

## Operations

After the Phase 17 migration, apply infra/phase18.sql. A database administrator must explicitly designate a verified account by UUID in mi_lab.coordinators. No public endpoint grants coordinator status. Remove the membership to revoke dashboard access. Audit published notes separately. Run scripts/check_phase17.sql against disposable PostgreSQL to include the panel tests. The [independent routing protocol](routing-validation.md) remains separate.

The library sends paginated queries to a read-only Vercel function. Ten records are returned per page and initial charts illustrate a sample. [Local mode](https://app.medintel.dev/library?local) downloads the full catalogue and enables reading pairs. Opening reading lists, comparing or exporting also loads the local dataset. Saved IDs stay in the browser. Failed remote searches fall back to the static collections.
