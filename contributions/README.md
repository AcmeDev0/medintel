# Propose a source

Open the source issue form or copy the example into a new lower-case JSON file here. Use one entry per file, up to 4 KB. Do not upload the paper, clinical data or dossier. Run `python scripts/check_proposals.py`. The examples below are illustrative. Check for existing references before submitting.

```json
{
  "kind": "regulatory",
  "market": "Nigeria",
  "title": "MANCAP",
  "url": "https://son.gov.ng/mancapservice/",
  "edition": "Service page",
  "rights": "link only",
  "checked": "2026-12-01",
  "status": "pending"
}
```

For a research record, use kind `research`, market `Global`, a canonical Europe PMC article URL ending with a PMCID, and rights `CC BY`, `CC0` or `metadata only`. The market indicates that the research library is international. Record actual study locations separately with supporting evidence.

## Review workflow

1. A contributor dates the source check and explains the proposed scope in a pull request. For a new authority domain, use the source issue form first.
2. CI checks metadata offline. It never downloads submitted URLs, runs contributor workflows with deployment secrets, or adds proposals to the index.
3. A maintainer verifies ownership of the official link, duplication, redirects and provenance. A subject specialist independently checks jurisdiction, currency, rights and any exclusions. Record the outcome and rationale on the PR. A merge here leaves the entry pending.
4. Promote in a separate reviewed change to the appropriate registry or collection script, with hash, regression case and licence check. Remove the pending proposal at promotion. Keep the blinded pilot fixed. For superseded or withdrawn sources, remove them from search, regenerate the affected index and link the correction record.

Use private reporting for any security findings. Maintainers must keep reviewer identities and unpublished decisions outside Git.
