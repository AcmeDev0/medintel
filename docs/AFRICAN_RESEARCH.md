# African research coverage

## Use the local interface

Open [Research Explorer](http://127.0.0.1:8000/research#africa) while the local service runs. Sign in with your personal MedIntel access key. Never enter a Google API key here.

1. Start with a domain and leave keywords empty for its full denominator. Each domain contains 500 papers.
2. Enter a topic such as **phototherapy**. All keywords must occur in one indexed passage or its title. The local database uses English stemming. No keyword goes to an external service.
3. Compare the five subregions. Select Nigeria to restrict the list below the table. The comparison table stays regional. Check **Require a mention in a methods section** for a narrower screen.
4. Open a linked source. Verify recruitment sites, participating facilities, data origin, study dates, study type and overlapping cohorts. A methods mention may describe another study, a review search, an external dataset or a comparator.
5. Choose **Prepare a local gap review** with a topic and country selected. Choose the project, population and outcome. This starts a fresh local map across all domains using the topic and country. It samples up to 25 topic matches, including potential negatives. The methods and domain filters do not carry into the map. Follow the [independent assessment procedure](RESEARCH_VALIDATION.md). Run a wider search before proposing new research.

## Results of screening

| Domain | Papers | Country in title, abstract or methods | Country in methods | Nigeria in methods |
|---|---:|---:|---:|---:|
| Neonatal care and phototherapy | 500 | 299 | 264 | 22 |
| Medical imaging and diagnostic AI | 500 | 15 | 13 | 5 |
| Biomedical devices | 500 | 17 | 16 | 2 |
| Digital health | 500 | 234 | 206 | 29 |
| Maternal and child health | 500 | 306 | 268 | 32 |
| Total | 2,500 | 871 | 767 | 90 |

The [country and subregion counts](africa-all.json) include 106 papers mentioning Nigeria. The [methods screen](africa-methods.json) is a subset. Another 124 papers mention Africa or African in the screened text without a recognized country. A paper mentioning Ghana and Nigeria counts once for Western Africa and once for each country. A multi-region study contributes to each matching region, so regional counts must not be summed to estimate unique papers.

Only 13 imaging and 16 device papers have a country mention in methods. This is first a **collection gap**. Check specialist engineering journals, African Journals Online, African Index Medicus and institutional repositories. Add non-English search terms, hospital and city names and local terminology. Review access rights separately before acquiring full text. Compare against a prospectively selected reference set and review negative examples before reporting regional differences.

## Sampling and limitations

The [original 500](../corpus/phase8.jsonl) are retained. The [2,000 additions](../corpus/phase9.jsonl) come from Europe PMC searches and PMC open-access XML. The [sampling script](../scripts/expand_library.py) prioritizes Africa and country terms before filling each quota from global searches. It uses 2015–2025 first publication dates, English language, supported CC BY or CC0 terms, version 1 full-text checks, identifier matching and duplicate screening. The regional query flag records how a paper was found. It carries no study-site judgment. Candidate ranking, title terms, archive availability and quotas introduce selection bias. No public claim of research absence or priority should be based on these counts alone.

The [name rules](../app/services/regions.py) cover 54 countries grouped following [UN M49](https://unstats.un.org/unsd/methodology/m49/overview/). Territories are outside this screen. The parser reads titles, abstracts and top-level sections with recognized methods headings. It ignores author affiliations and references. It uses longest matching names, a few aliases and exclusions for common ambiguities. It can miss demonyms, unlisted languages, abbreviations, city-only reports and nested methods. It can count incidental or negated mentions. Follow up with local subject specialists and two independent screeners. Record disagreements and adjudicate against the full article. Check licence, retraction status and any later version before relying on findings.

## Reproduce locally

Run from the repository root in the installed Python environment.

```sh
python -m scripts.setup_research_model
python -m scripts.collect_library
python -m scripts.map_regions
python -m scripts.index_library --workers 2
python -m scripts.validate_library
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The model and restoration steps require internet access. The fetcher verifies source status on each run and disables the shared library during refresh. Check changed or unavailable papers before proceeding. The indexer resumes matching articles. Keep the directory `data/africa-library` private. The [validation output](phase9-results.json) includes engineering checks and a known-item benchmark. The 10 questions use title-informed targets. They are unsuitable for estimating broad retrieval quality. Use the new blank `review.csv` in that directory and two independent copies for [passage assessment](PHASE8.md#independent-passage-review). Save completed reviews under distinct names before rerunning validation.

For a new candidate sample run `python -m scripts.expand_library`. It uses a separate discovery directory. Verify eligibility and review all metadata before replacing a frozen collection. The original Phase 8 files remain separate. A queued worker also needs access to its own copy of the same verified snapshot. The current hosting blueprint does not install or replicate these private files.

## Preventing secret exposure

Keep credentials and review data out of version control. Install Gitleaks and run `git config --local core.hooksPath .githooks` on each fresh clone to enable the staged secret check. CI performs its own scan. After a sensitive history rewrite use a fresh clone, coordinate outstanding work and avoid merging old branches. Revoke exposed keys at the issuer. Review any forks or cached references under [GitHub's cleanup guidance](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository).
