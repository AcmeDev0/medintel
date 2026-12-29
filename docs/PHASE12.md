# Phase 12 · Public beta and Nigerian manufacturing

## A ten-minute webinar

**Minutes 0–2.** Open [MedIntel](https://medintel.dev), pause a full-text spotlight and choose Compare similar studies. Read a title and open the original. Ask what the studies have in common and whether their populations differ. Switch to Drug delivery and show a discovery-only title. The public catalogue covers 5,000 papers. Workspace answers use 2,800 full texts.

**Minutes 2–5.** Search for Nigeria phototherapy. Open an article and look for where the study took place. In a demonstration project, ask which passages describe newborn care in Nigeria. Compare the citation with the original text. A mention in a background paragraph is insufficient to establish location. Explain that the expert pilot is independent and results are pending.

**Minutes 5–9.** Open the [manufacturer planner](https://medintel.dev/regulatory.html). Use a fictional locally manufactured medical device and select a Nigerian contract manufacturer. Leave MANCAP pending. Identify which party should apply, inspect the guidance links and request classification. Demonstrate the conditional SON checklist using a hypothetical confirmation. Choose a next check date, export the preparation file and save the plan in a separate workspace project. Stage and date are manual entries. They do not trigger notifications.

**Minute 10.** Invite 15–25 research volunteers and a separate group of manufacturers and regulatory specialists to test fictional cases. Do not show private reviewer data. Do not collect commercial documents, patient records, credentials or confidential formulations.

## Manufacturer pilot

For a first usability test, compare a packaged food producer, an electrical appliance maker and a medical device team. Have each prepare a checklist from the agency sites and a comparable checklist using MedIntel. Alternate order across participants. Ask two independent specialists to score missing items, unnecessary steps, unsupported instructions and wrong agency referrals. Record time to a reviewable file separately from agency processing time. Escalate conflicting rules and suspend disputed instructions. Obtain any required research approvals and consent before collecting data for publication.

[SON MANCAP](https://son.gov.ng/mancap-faq/) covers local certification. Only add detailed certification tasks after the user reports confirmation from SON. [NAFDAC registration](https://registration.nafdac.gov.ng/) is a separate process. Verify the current checklist for the exact product. Older agency PDFs may have passed their review dates. [CAC](https://cac.gov.ng/services/company-registration) and [NESREA](https://nesrea.gov.ng/permits/) address company and environmental questions. Additional sector, state and local procedures may apply.

The planner uses versioned prompts from [routes.mjs](../beta/routes.mjs). These are preparation questions pending specialist review. Changing a profile resets its ticks and follow-up fields. One plan is saved per project on explicit save. Bump the rule version when requirements change. Have a second reviewer verify current authority, exact section, effective date and superseding documents. There is no automatic regulatory update feed, direct filing or approval decision.

## Research methods addendum

The [Phase 11 protocol](PHASE11_MANUSCRIPT.md) retains its frozen benchmark. This release adds a separate discovery sample of 550 records per field through the [Europe PMC API](https://www.ebi.ac.uk/europepmc/webservices/rest/). The [query script](../scripts/phase12_discovery.py) selects English MED records from 2015–2025 using open-access and licence filters and excludes previously indexed IDs. Search order can change. Use the committed discovery.json snapshot to reproduce this release. Metadata alone cannot substantiate a finding.

The [pairing script](../scripts/phase12_pairs.py) sums existing passage vectors per article, normalises each sum and selects the three other articles with highest cosine similarity. Only identifiers are published. This is a reading suggestion, with no claim of scientific agreement. Before assessing usefulness, sample across all five indexed fields and have reviewers rate relevance independently without seeing similarity scores. Report uncertainty and disagreement alongside the sample denominator.

Run `node beta/phase12.test.mjs` and `node beta/lab-flow.test.mjs` for integrity and simulated project checks. Rebuild only with the full local indexes. Keep raw papers, project state, keys and review decisions outside the deployment directory.
