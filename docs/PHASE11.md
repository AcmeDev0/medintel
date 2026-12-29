# Phase 11 · Research beta and validation plan

[Library](https://medintel.dev/) · [Workspace](https://app.medintel.dev/workspace) · [Register](https://medintel.dev/regulatory.html) · [Privacy](https://medintel.dev/privacy.html)

## What a visitor can try

Open a featured paper, pause the rotation, choose a field and select a publication period. Check the full article before interpreting a finding. Five editorial stories are keyed to specific papers. Other slides use titles, indexed terms and counts from this collection. Related papers may share just one term. The browser shuffles the collection after a cycle. No prompts or article text go to a hosted language model. The year buckets cover different durations and the collection is deliberately sampled, so counts cannot show publication trends.

Create a researcher account and generate a recovery code in account settings. Store it privately. Generating another invalidates the old one. Recovery consumes the code before the password update, so an interrupted update can require assistance. No email reset is available. Export work before deleting an account. Do not enter patient information.

## Adoption exercise

Recruit 15–25 volunteer students, researchers and evidence reviewers as an initial usability target. Include users on phones and limited connections. Ask each to create a project, find evidence on neonatal phototherapy in Nigeria, open a citation, distinguish study setting from affiliation, inspect the map and save an evidence-linked draft. Record where help was needed and whether the cited text supported the statement. Use fictional project data. Stop if another user's work appears or an unsupported assertion is presented as verified.

Optional measurement starts only on enrolment. Account settings allow withdrawal and erase the associated daily events. The operator [aggregate queries](../infra/phase11_report.sql) count participating accounts and feature use. Day-seven return requires a visit exactly seven calendar days after joining and a complete follow-up day. Do not infer total adoption from volunteers. Keep small groups private. Obtain institutional ethics guidance and separate informed consent before using human data in research.

## Regulatory intelligence

The register exposes a versioned inventory of 146 sources with 17 pilot candidates. Eligibility for validated guidance is zero at this release. Assign a jurisdiction specialist and an independent reviewer to check the issuing authority, current version, effective date, intended use, exceptions and exact section. Resolve discrepancies and archive the source digest before promoting any requirement. Recheck for amendments before reuse. The register does not monitor amendments automatically.

## Reproduction and operation

- Keep the original 2,500-paper evaluation snapshot separate from the 250-paper supplement and [50 regional additions](../corpus/phase11.jsonl). The combined cloud index has 2,800 papers and 132,206 passages. Regional search hits require study-site review.
- Follow [workspace setup](phase10h.md) and [dashboard setup](phase10i.md). Run `python -m scripts.phase11_regional` in a separate process to rebuild the regional sample. Use the regional option in `scripts/lab_load.py` for the additional index. Regenerate the register with `python -m scripts.regulatory_registry`.
- Apply [the migration](../infra/phase11.sql) once after workspace setup. Deploy [account](../infra/account/index.ts) with gateway JWT verification disabled for unauthenticated recovery. The handler verifies authenticated actions itself. Keep the service key in the server environment. Publish only the lab build output.
- Run `pytest`, `node beta/test.mjs`, `node beta/lab.test.mjs` and `node beta/lab-flow.test.mjs`. Run the [account smoke test](../scripts/test_phase11.py) with disposable credentials only. Review [publication methods](PHASE11_MANUSCRIPT.md) before reporting outcomes.
