# Evaluating evidence discovery and study-setting attribution in MedIntel

**Protocol and draft methods for a software evaluation**

## Research question

Does hybrid retrieval improve document precision among the first five results compared with keyword search on a fixed health-research question bank? Can reviewers distinguish studies conducted in Nigeria from incidental mentions?

## Design

Freeze the [question bank and retrieval pipeline](../scripts/evaluate_pilot.py), paper manifests, commit, ranking configuration and result pool before assigning reviewers. Preserve the original 2,500-paper evaluation separately from the expanded 2,800-paper public index. A new index requires a separately labelled rerun. Record exclusions, duplicate IDs and failed downloads. Use independent held-out questions for confirmatory analysis after tuning.

The bank covers five fields with 18 ordinary questions and two negative controls per field. Pool results across systems, mask rank and method, and obtain two independent ratings per item. Keep initial ratings unchanged. Refer disagreement and uncertainty to a third reviewer. Leave unresolved items unscored and report their number. The [five-paper feasibility exercise](PHASE10_PILOT.md) tests the review workflow separately. It cannot establish system performance.

## Analysis

Use only questions for which every pooled result has a resolved label in both arms. Count missing ranks as zero and exclude wholly empty pools, reporting those exclusions separately. Average the number of relevant papers divided by five. Estimate hybrid minus keyword precision with 2,000 paired question resamples with replacement, seed 11, and percentile limits at 2.5% and 97.5%. Suppress intervals below two questions. Interpret small samples descriptively. Report success at five, per-field denominators, positive hits on negative controls, initial agreement, disputes and adjudication counts. For study setting report the confusion matrix, precision and recall. Undefined ratios remain missing.

## Results and limitations

Populate only after independent review. Report the number assigned, completed, adjudicated and unresolved before presenting effect estimates. Describe errors with source identifiers and checked passages. No inference of clinical efficacy, regulatory compliance or research novelty follows from retrieval. Open-access selection, quota sampling, shared documents across questions and incomplete reviews limit generalisability. The bootstrap treats questions as independent and does not correct selection bias.

Before submission, record ethics determination, reviewer qualifications and conflicts, contributions, funding, software version and data availability. Publish permitted aggregate results and reproducible code. Keep individual ratings, account identifiers, notes and access codes private.
