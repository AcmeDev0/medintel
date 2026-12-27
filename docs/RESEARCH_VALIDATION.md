# Research coverage validation

## What the benchmark measures

The coverage map flags sampled records when their titles or eligible abstracts mention terms for a setting and a population. The benchmark asks whether the underlying study actually concerns both. Its unit is one publication paired with one map cell. It measures matching within a saved sample. It cannot establish coverage across the literature, novelty, clinical benefit, evidence quality or proposal feasibility.

## Pilot procedure

1. Agree on a topic, eligibility criteria, setting boundaries and population definitions before looking at predictions. Include different locations and populations and decide how to handle multiple reports of one cohort. Keep development searches separate from evaluation searches.
2. In Research Explorer choose **Map research gaps**. Select the project, enter public search terms and save. Record the date, search criteria, unavailable libraries, duplicate handling and eligible publication count. Rerun failed searches before using the results in a formal comparison.
3. Grant two qualified, distinct research reviewers or experts access to the project. The plan creator cannot supply reference labels. Reviewers should work separately and record their decisions before examining mismatches. The shared project history is visible to members, so this is not a blinded study.
4. Open **Evidence Workbench → Research dashboard or Reviewer dashboard → Validate map coverage**. Choose a saved search and cell. Read the original publications, including records the map did not flag. Excluded records and trial registrations are outside this benchmark.
5. Choose **include** when the study covers the specified setting and population, **exclude** when it does not, and **uncertain** for inaccessible or ambiguous reports. A country in the background discussion alone does not establish the recruitment site. For this benchmark the outcome is not an eligibility condition.
6. Document eligibility decisions, source locations and reasons for uncertainty. Save every paper in the cell together. Repeat for all cells. Updated submissions replace only that reviewer's current labels. Audit history retains prior submissions. These decisions do not endorse gaps, grade papers or accept regulatory evidence.
7. Download the **Full review record** JSON. The benchmarks section is keyed by plan item ID. It includes cell counts, disagreements and identifiers of false matches and missed papers. Keep the export private. Record unresolved disagreements separately and document any corrections before an updated submission.

## Interpreting results

Only unanimous include or exclude decisions by at least two distinct reviewers are scored. Unreviewed, uncertain and disputed pairs are reported separately. Precision is true positives divided by all predicted positives among scored pairs. Recall is true positives divided by all agreed positives among scored pairs. A zero denominator displays a dash and exports as null. Report both the scored count and the total eligible pairs. Cells overlap, so the denominator is not a count of independent studies.

The regression test in tests/test_workbench.py uses deliberately incorrect matches and synthetic labels. Run `python -m pytest tests/test_workbench.py -k map_benchmark` to verify calculation, access controls, stale edits and export consistency. Results on this fixture are software checks only. No real expert performance estimate ships with MedIntel.
