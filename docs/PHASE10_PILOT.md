# Proposed Phase 10 pilot

## Decision

Can researchers reliably find and check the right evidence, including evidence about study settings in Africa? Keep the pilot closed. A lack of matches is a reason to widen a search. It cannot establish novelty.

## Retrieval regressions to investigate first

The [2,500-paper benchmark](phase9-results.json) found eight of ten designated papers in the first five passages, compared with ten on the original 500. The missed targets concern skin-to-skin care alongside phototherapy for newborn jaundice (PMC10112003) and two-view mammography (PMC10869685). Inspect the five returned passages for each query. Record whether they give useful alternative evidence, repeat one article, miss terminology or fail to address the question. Compare document-level diversity, medical synonyms and reranking on development data. Reserve new blinded questions for the decision to release. The partial-title control found 45 of 50 targets in the top five, using a different set of titles from Phase 8.

## First exercise

Start with neonatal phototherapy in Nigeria. Recruit a neonatal specialist and an evidence synthesis researcher with experience searching African sources. Ask each to independently specify eligible populations, devices, outcomes and study settings before showing any results. Use the [regional screen](AFRICAN_RESEARCH.md) and record how eligibility changes when a methods mention is required. For every included source record the PMCID, DOI, relevant section and the evidence of actual recruitment or data collection in Nigeria. Keep studies that only discuss Nigeria separate. Have a third reviewer adjudicate conflicts.

## Proposed evaluation

| Task | Proposed sample | Measure |
|---|---|---|
| Passage review | Existing 50 excerpts, two blinded ratings per case | Relevant, irrelevant, uncertain, reasons and agreement |
| Retrieval | 100 independently written questions, 20 per domain, including questions outside the collection | Precision at five, success at five, missing evidence and unsupported answers |
| Country detection | 100 publication and country pairs balanced across domains and flagged and unflagged examples | Study site versus background, affiliation, review or ambiguous mention |
| Citation audit | Each factual claim in the pilot outputs | Source identity, passage, qualifiers, contradictions and omissions |
| Usability | 20–30 consenting researchers and students after safety review | Task completion, time, citation checking and misleading gap interpretations |

Set the primary metric, scoring rules and acceptable error thresholds before opening the held-out results. Keep a permanent split between development and evaluation questions. Compare keyword-only and hybrid retrieval on the same snapshot. Report differences by domain and subregion, sample sizes, uncertainty and unresolved labels. For enriched samples report stratum-specific results. Do not extrapolate the deliberately balanced sample to prevalence in the literature.

## Before inviting participants

Use public research questions and published evidence only. Arrange appropriate institutional review for the proposed evaluation. Document consent, retention, withdrawal, reviewer conflicts and incident reporting. Use separate named accounts and isolated projects. Verify that unrelated users cannot access records and that no private material goes to external services. Keep participant identifiers and ratings outside Git. Pause the pilot for any disclosure, fabricated citation or unsafe interpretation. Resolve issues and repeat the affected tests before considering public access.
