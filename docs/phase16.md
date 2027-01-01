# Phase 16 workspace guide

## Coverage and trust

The 10,000-paper cloud collection combines 2,800 previously indexed papers with 7,200 representative article passages. Each additional paper has one section-linked extract with title context, licence, attribution, domain and MiniLM embedding. It is possible to miss a finding from a different section. Read the original before making a claim. The complete supplement sections remain available in local FTS5 search. The other 15,000 records are discovery metadata only.

The public library and evidence map use the same static metadata snapshot. The homepage loads neither papers nor the PDF engine. Use the workspace for authenticated search. Reference links open the original paper. Project scope is checked both in the database and on the client. Old answers are not retroactively rewritten.

## Feedback and error control

* Use the citation controls to mark relevance or exclude a source for the same set of search terms. The most recent 100 preferences are part of your private project. Clear them with Reset feedback. These signals affect ordering and exclusion, never the contents of evidence. Existing conversations and already drafted proposals retain their original contents.
* The local language model can select complete quoted sentences only. An unsupported candidate, changed number, changed negation or invalid citation is discarded. A source can still be wrong, outdated, misleading in isolation or irrelevant. A relevant passage is not proof of benefit or compliance.
* The Nigeria phototherapy review remains blinded. A coordinator can privately export the completed five-paper packet and run `python -m scripts.review_candidates <private-export.json>` outside Git. Two independent judgments are required. Disagreements and uncertainty need an independent adjudicator. Partial, unsupported or contradicted claims produce caution candidates. The candidate output contains PMCID and a limited label only. The tool never updates production.
* Keep candidates private until the pilot is closed and publication permission is established. Verify original packet IDs, claim and passage anchors, check the labels with the study lead, then compare held-out query results with and without the change. Review removals, geography errors and citation support. Release only approved public labels in `beta/evidence-policy.mjs` through a reviewed pull request. Roll back by reverting that change. No project feedback, unreviewed submission, invited opinion, file or reviewer identity enters a shared model. The evidence-policy module ships empty initially.
* A manufacturing review is separate. Use Company, documents and inspections → Independent regulatory review → Check review. Check that the opinion belongs to the current saved profile. Address outstanding issues in the case's corrective action plan. An invitation does not verify credentials. A case stage records the user's report only.

## Manufacturer cases

Open Manufacturer in a signed-in project. Describe the product, then use Case details & history and Save case. Use a distinct name to save another case. A project supports 12 cases, each with a stage, review date, checklist and the last 15 save events. Old single-case projects remain readable. No filing or external sending occurs. In Prepare documents choose an evidence index, enquiry or corrective action plan. Edit and download before leaving. Document text and PDF results are not part of the cloud case.

Under Assess dossier privately, supply a redacted PDF of up to 12 MB and 30 pages, or plain text exports. A sparse page can trigger optional in-browser OCR. OCR uses hash-checked engine assets from a CDN. It can make mistakes or miss images on mixed text pages. Check every flagged page against the original. Password-protected PDFs need an unlocked copy. File parsing is local and separate from opt-in Gemini requests. Do not put confidential details into chat.

## Reproduction

1. Restore the [local snapshot](phase15-library.md) and run `python -m scripts.setup_research_model` if needed. Run `python -m scripts.cloud_vectors`. The ignored local cache is specific to this snapshot, encoder and selection method. Use a clean cache when changing them.
2. For an administrator-managed database with the existing workspace schema, use `python -m scripts.cloud_batch OFFSET SIZE` and bind its output to the parameter in `infra/phase16_import.sql`. Use bounded batches. The SQL adds missing papers only and does not replace pre-existing passages. Compare receipts, count distinct IDs, check non-null vectors, and run `python -m scripts.cloud_smoke16` only with disposable workspace accounts.
3. For a web build run `npm install --prefix data/pdf-lib pdfjs-dist@6.5.438 --omit=optional --ignore-scripts`. The builder checks the exact PDF.js browser assets against pinned hashes. Configure the documented public workspace variables and run `python scripts/regulatory_build.py`. Only deploy the staged allowlist. For large requests upload static files separately by their deployment digests.
4. Run `node beta/phase16.test.mjs`, the existing browser-flow tests and `python -m pytest`. No actual participant decisions are needed for regression tests.
