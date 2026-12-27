# Phase 8 research library and validation pilot

> Historical results for the first 500 papers. Current commands build the [2,500-paper collection](AFRICAN_RESEARCH.md) in a new directory. For the original setup, use the Phase 8 revision in a separate working directory.

## What a researcher can do

Sign in at `/research#catalogue`. Search the full collection or choose a domain. Try *What makes early kangaroo care difficult for families in Uganda?* Inspect the section, passage number, article link and attribution. Check the original paper before citing any finding. Results are extracted text and may repeat a paper.

To compare studies, first choose a project you own under **Project full text**. Return to the search results and select **Prepare project import**. Verify the PMCID and confirm the import. This copies that version into the project. The option to send text to Gemini starts unchecked. Select two to eight imported papers for comparison. With a separate queue worker the same local snapshot must be installed on that worker.

For a coverage exercise, open **Map research gaps**, choose the local sample and save a search. For example, use *kangaroo care*, Uganda, infants|neonates and breastfeeding. Every keyword must match the title or text of the same indexed passage using SQLite full-text search. The best matching passage determines each paper's order. Up to 25 distinct papers advance to title and abstract screening. The [coverage review procedure](RESEARCH_VALIDATION.md) lets two independent project reviewers check the predictions. Local maps are marked partial, have no opportunity score and cannot be endorsed for proposals. Run the broader search to include registries and other publications.

## What the sample covers

| Research domain | Full texts | Selected via regional query | Earliest XML year 2025 |
|---|---:|---:|---:|
| Neonatal care and phototherapy | 100 | 35 | 57 |
| Medical imaging and diagnostic AI | 100 | 8 | 84 |
| Biomedical device development | 100 | 3 | 16 |
| Digital health and health informatics | 100 | 35 | 95 |
| Maternal and child health | 100 | 35 | 60 |
| Total | 500 | 116 | 312 |

This is a purposive English-language pilot from Europe PMC and the [PMC open-access archive](https://pmc.ncbi.nlm.nih.gov/tools/pmcaws/). The [frozen manifest](../corpus/phase8.jsonl) contains bibliographic fields, domain, licence links, source links, retrieval date and XML SHA-256. It excludes abstracts, article bodies, vectors, reviewer answers and private project records. The repository licence does not supersede article rights. Follow original attribution terms and check third-party material separately.

- The [collector](../scripts/collect_library.py) records exact terms. It considered up to 250 candidates per search in provider order. It first targeted up to 35 per domain matching Africa or specified African country names in titles or abstracts, then filled the remaining places globally. A match does not confirm study location. Assignment is exclusive even where topics overlap.
- First-publication dates were restricted to 2015–2025. The issue year in the manifest may be later. All 19 records with 2026 or 2027 issue years have a 2025 electronic publication date. The sample spans 189 journal labels. One full text lacks an abstract. Only 16 neonatal titles explicitly mention phototherapy.
- Version 1 XML must pass PMC open-access and retraction checks, have one supported CC BY or CC0 licence with attribution, contain at least 4,000 body characters, and pass publication type, identifier and title screening. The sample includes 495 CC BY articles and five CC0 articles. Reviews and case reports are eligible. Title screening removed incidental low-cost matches. One supplementary search targeted electronic stethoscopes.
- The validation script checks for duplicate PMCIDs, PMIDs, DOIs, normalized titles and byte hashes. Distinct papers can report the same cohort. A professional still needs to verify study design, study independence, relevance, current notices and scientific quality.
- This is a single archive with strong recency, language and access biases. Sparse coverage cannot establish novelty. Before scaling, screen additional regional sources, older papers, missing terminology, datasets and trials against explicit inclusion criteria. Track excluded records and overlapping cohorts.

## Install or reproduce locally

Run from the repository root in the project Python environment after installing requirements.

```sh
python -m scripts.setup_research_model
python -m scripts.collect_library
python -m scripts.index_library --workers 2
python -m scripts.validate_library
```

The first two commands need internet access. Restore uses fixed PMC endpoints and exact hashes. It rechecks current PMC flags even for cached files. An incomplete refresh disables shared searches and new sample imports until a successful recheck. Re-run after transient errors. Investigate a changed hash, rights change or retraction before creating a reviewed replacement snapshot. Check for later versions and corrections manually. Existing project copies and saved analyses need separate notification and review. Run another status check before each pilot and public release. No background update service runs.

For exploratory sampling, `python -m scripts.collect_library --discover` writes a separate candidate set under `data/research-library/discovery`. Search results can change. Review candidate decisions before freezing a new manifest. A clean rebuild in a separate workspace preserves previously reviewed versions.

The local SQLite index uses one normalized 384-dimensional MiniLM vector per passage and SQLite FTS5. Search combines lexical and semantic rankings, phrase and term matches and a penalty for repeated papers. Domain filtering happens before ranking. JATS section prose is split into windows of up to 220 tokens with a 32-token overlap. This excludes some structured content such as image data, supplementary files and standalone tables. Exact vector scanning suits this pilot. Measure latency and load before expanding it.

The shared index opens read-only through authenticated, rate-limited routes. It is independent of user projects and regulatory approvals. The API checks the reviewed file list, index metadata, model version and successful PMC status check. Keep the data directory private. Back up storage and test restore before a pilot. Neither the database nor source texts are bundled in the public repository or container.

## How to interpret validation

[Machine results](phase8-results.json) record SQLite integrity, source-derived passage and section checks through a successful validation run, vector dimensions and normalization, domain counts and two retrieval checks. The test compares stored text to freshly split XML and checks the full-text index entries. It does not independently re-embed every passage.

1. The title control uses the first eight title words of ten papers per domain, selected by sorted XML digest after excluding the ten question targets.
2. The known-item test uses two questions per domain derived from selected article titles before running retrieval. A hit means the designated PMCID appears among the five highest-ranked passages across all domains. Mean reciprocal rank at five assigns zero to a miss. Other relevant papers may rank above the designated paper. These are engineering checks with known targets. Neither measures clinical validity, recall across the literature or the correctness of a generated answer.

### Initial retrieval results

The 500 papers yielded 22,720 passages. Across 50 partial titles the target was first 41 times and appeared in the first five passages 48 times. Inspect PMC11612547 and PMC13492532 as misses before tuning. Across ten title-informed questions the designated paper ranked first seven times and appeared in the first five passages ten times. Mean reciprocal rank at five was 0.8033. These small tests share a collection with the retrieval system. The next evaluation needs independently written questions and reviewer judgments.

### Independent passage review

The local file `data/research-library/review.csv` contains the ranked excerpts in case ID order with rank and target hidden. Validation regenerates this blank template. Give two separate copies to independent reviewers and save their work under different names in the ignored data directory. Do not share the benchmark answer file with reviewers before scoring. Record reviewer identity, qualifications, assignments, conflicts and date separately in protected records.

Pair domain specialists with an evidence synthesis researcher or health sciences librarian. Match neonatal and maternal questions to clinicians or public health researchers, imaging to a radiologist with AI evaluation experience, device studies to a biomedical engineer, and digital health to a clinical informatician. A coordinator can combine independent domain assignments into two complete files.

For each case read the question and excerpt, then check the article, population, setting and methods. Change only **label** and **rationale**. Mark **relevant** for direct evidence addressing the question, **irrelevant** for incidental overlap or a different question, or **uncertain** if essential context is missing. Explain the decision with a source location. A relevant passage can report a negative result or a weak study. Flag misattribution, missing qualifiers or suspected corrections for adjudication.

```sh
python -m scripts.score_library data/research-library/first.csv data/research-library/second.csv
```

Report raw agreement, three-category Cohen's kappa when defined, consensus relevance counts and unresolved cases. The script cannot verify reviewer identity or independence. Resolve disputes with a third reviewer. Preserve the original labels and report the unresolved denominator. Do not treat the consensus-only fraction as overall precision. Test a separate, prospectively defined question set with independently collected relevant and non-relevant studies before making any general performance claim.
