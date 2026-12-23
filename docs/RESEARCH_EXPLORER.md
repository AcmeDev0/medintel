# MedIntel Research Explorer

Research Explorer helps students and investigators decide which question to pursue. Evidence Workbench records how a team supports a project claim and who reviewed it. Both use the same accounts, project permissions and audit history.

## Proposal assistant

1. In Evidence Workbench, open a saved Phase 4 plan. A different project expert or research reviewer must endorse the opportunity and select a matching publication. At least one endorsement is required. Each reviewer's latest decision counts. Resolve any outstanding revision or unsupported decisions before drafting.
2. Expand the opportunity and select **Open proposal assistant**. The starting title, problem, question and objective come from the search snapshot. The default scoping review is editable. Choose a scoping review, cross-sectional study, cohort study or qualitative study to see tailored prompts. These prompts guide the researcher. No sample size, costs or results are inferred. Changing design preserves entered text, so recheck each section.
3. Include the endorsed papers and optionally other matching publications. Open the originals, check applicability and describe support and limitations for each citation. The server supplies bibliographic metadata and available abstract excerpts from the snapshot. Authors remain responsible for the interpretation and any additional statements they type. No external model receives proposals.
4. **Save draft** stores a new immutable version shared with project members. Local unsaved edits are lost on closing. To submit, complete sampling, instruments, analysis, ethics, timeline and budget, and add an evidence note per citation. The hypothesis is optional. Expand a version to inspect or download a text proposal with numbered notes, references and reviews.
5. A named expert or research reviewer who neither created the plan nor authored a proposal version can review the latest submission in the same screen. A reviewer can recommend, request changes or decline, with reasons. The original gap reviewer can assess the proposal if independent of authorship. All assessments stay with their version. A new submission requires a new review. Changed gap assessments pause review until endorsement is current and a new version is submitted. A recommendation does not grant ethics approval, authorise recruitment or change evidence decisions.

The authenticated API uses GET and POST at `/api/discovery/{project_id}/{item_id}/proposals/{cell_id}`. Use the current endorsement sequence and version count from GET when posting sections, notes keyed by record ID and a submit flag. POST to the same path with `/reviews` appended to assess a submitted version. Concurrent changes return a conflict. Project JSON exports retain the proposals and assessments.

## Research planning

1. Open `/research` and expand **Map research gaps and plan a study**. Choose a project. Only public topic keywords go to Europe PMC and ClinicalTrials.gov. The other criteria stay local. Each successful or partial run creates an immutable project snapshot with a new Workbench item.
2. Try `neonatal phototherapy` for the keywords, `Nigeria|Nigerian, Ghana|Ghanaian` for settings, `infants|newborns|neonates, mothers` for populations and `bilirubin` for the outcome. Separate up to five groups per axis with commas and up to five terms per group with vertical bars. Terms use case-insensitive whole-word or phrase matching. Include spelling and plural variants explicitly.
3. Inspect source counts and failures. The two Europe PMC queries cover PubMed and the wider collection respectively. These collections overlap. Each query and the registry search return up to 25 candidates. Identifier, normalised DOI and PMCID matches merge transitively. Duplicate records retain their source links and a correction or retraction flag excludes the group. Related articles and trial registrations can describe the same cohort. Check the original records before counting independent studies.
4. Select a map cell. Counts require mentions of both the setting and population within the same record. Eligible abstract text is limited to the first 5,000 characters under supported terms. Otherwise publications use titles. For registrations the setting can also match a reported site country. Mentions may concern background literature or excluded groups. Review the full texts using Phase 3 before relying on the results.
5. Inspect the draft question, objective, methods and next steps. A paper with an English limitation or future-work marker adds two points (maximum four). Each paper mentioning the outcome adds one (maximum two). Any registry overlap subtracts one, floored at zero. Scores prioritise manual follow-up. They do not measure clinical importance, feasibility, evidence certainty or novelty. Cells without papers stay unranked. If a search fails, all scores and endorsements are withheld. Retry with a new run. If every search fails nothing is saved.
6. In `/workbench`, open the same project and choose **Inspect research plan**. A different member with the expert or research_reviewer role can request revision, mark a lead unsupported or endorse further investigation with a matching publication. All judgments retain identity, rationale and time. Read conflicting judgments together. Reviews do not update regulatory approvals or evidence acceptance. Download the plan with its review history from this screen.

The authenticated endpoint `POST /api/discovery/plans` takes strings for project_id, keywords and outcome, plus two arrays of groups named settings and populations. `POST /api/discovery/{project_id}/{item_id}/validations` takes opportunity_id, decision (endorse, revise or unsupported), rationale and a reference ID from that cell. Snapshots retain metadata, abstract hashes and at most one eligible signal excerpt per record. No full abstract field is saved.

## Project full text

Run `python -m scripts.setup_research_model` after installing dependencies. The installer verifies the archive and extracted model files. For Docker, prepare the model on the host and mount the model directory at `/app/data/research-model`. Keep `RESEARCH_INDEX_DIR` on persistent storage outside public static files. Use the same workbench and index directories on restart.

1. Create a private project in the workbench. Open Research Explorer with the same account, expand **Project full text**, select the project and open **Indexed papers**.
2. As owner, upload a text PDF (at most 500 pages), UTF-8 text or Markdown within the configured upload limit. Supply a stable ID, title, publisher URL and permission basis. Only use documents cleared for the entire project. Patient information is not screened automatically.
3. Alternatively, use a PMCID such as `PMC13778043`. Only the identifier goes to [Europe PMC](https://europepmc.org/RestfulWebService). The importer checks identifiers, licence links and selected correction flags. It handles a subset of CC BY and CC0 XML and extracts abstract and body prose. Check licence exceptions and current status on the original. Images, tables, references and supplements may be absent. Section labels replace PDF page numbers.
4. Search without an API key. The owner separately permits external processing per document. A member must also request synthesis before Gemini receives the question and up to six permitted hits. Verify quoted passages and author interpretations. Saving transfers citation details, hashes, scores and any short quoted claims to the workbench history. Whole passages stay in the research index.
5. To replace an uploaded source choose **Replace version** and reconfirm permissions. For PMCID updates withdraw and reimport. Withdrawal removes the searchable text and vectors. Existing project snapshots and backups persist. Keep original files for recovery. Stop the server before backing up or restoring the workbench and index directories together. Retain any SQLite sidecar files.

### Engine internals

`app.services.research_index.ResearchIndex(path, model)` accepts an encoder with a versioned name, text splitter and batch encoding method. The API checks project membership before selecting a project database. Reuse the service only behind equivalent access checks. No regulatory manifest, Chroma collection or expert pilot decision is touched.

Each passage uses up to 220 tokenizer units with 32 units of overlap within a page or section. The index transaction replaces passage text, FTS5 terms and normalised float32 embeddings together. Matching uploads skip inference. Incompatible model IDs require rebuilding from originals in a fresh directory. Extraction is bounded to two million characters and 3,000 passages per document. Scans require OCR elsewhere.

Retrieval combines up to 60 BM25 and 60 cosine candidates with reciprocal rank fusion. A deterministic second pass scores rank, similarity, term coverage and exact phrase matches and penalises repeated sources. The API returns at most eight passages. The 0.30 cosine cutoff, rank weights and diversity penalty are starting heuristics. Scores are not probabilities. The exact vector scan runs in batches of 512 and scales linearly per project. Benchmark before moving to larger collections. Indexing is synchronous. Limited live literature searches and full-text project searches remain separate.

## A first exercise

1. Open `/research` with a personal key. For an offline demonstration choose the local collection, enter **phototherapy** and try **power** as the focus phrase. The default collection is fictional.
2. For a live comparison choose PubMed, enter **phototherapy Nigeria** and try **power interruptions**. Try synonyms separately. Broaden to Europe PMC and check ClinicalTrials.gov. Record retrieval dates and review titles for relevance. PubMed and Europe PMC overlap, so never add their totals.
3. Use the question field for the analysis you want. Only keywords reach search providers. The focus phrase checks a literal substring in retrieved titles and available abstract text (first 5,000 characters). It does not restrict the upstream search. Trial searches show registry status, title, start year and results flag. A registry match can come from a field outside the title.
4. For eligible literature, optionally request a Gemini comparison. Check the cited abstracts against the original studies. RIS export provides basic metadata for Zotero with author strings in notes. Check citation fields before citing.
5. To save a search, first create or join a project in `/workbench`. Reopen Explorer and select the project before searching. Each submission creates a separate review item. Check **Inspect literature search** in the evidence matrix. JSON export includes the search snapshot, retrieved identifiers and appraisals. CSV contains the planning item only.
6. An administrator can issue a **Research reviewer** account. A project owner must grant that account editor access under **Project access**. Editors can see, edit and export the whole project. Use a dedicated project for a limited review. The reviewer opens the literature search, records a rationale and selects **Broaden the search**, **Worth investigating** or **Gap unsupported**. Source experts with membership can also appraise. Appraisals are recorded separately from project evidence acceptance. Independence is a team procedure.

## Current architecture

```mermaid
flowchart LR
    K[Keywords] --> P[PubMed via Europe PMC or broader Europe PMC]
    K --> T[ClinicalTrials.gov]
    K --> L[Permitted local collection]
    P --> M[Study records and sample coverage]
    T --> M
    L --> M
    P --> A[Eligible abstract text]
    A --> G[Optional Gemini comparison]
    G --> V[Exact quotation checks]
    V --> S[Private project search snapshot]
    M --> S
    S --> R[Research appraisal]
    R --> W[Evidence Workbench]
    C[Separate guidance registry] --> E[Source expert review]
    E --> W
```

Each search samples up to 25 records from one library. Literature retrieval deduplicates matching IDs and DOIs within the page. It excludes flagged retractions and errata from counts where the publication type identifies them. The abstract allowlist currently accepts only Europe PMC records labelled CC BY or CC0. Metadata may be incomplete. Verify the original terms before broader use. Local abstracts and clinical registry records stay outside external AI calls. Gemini receives up to six abstracts, prioritising focus matches. Quotes are checked against the specific supplied text. Interpretations require expert checking. The regulatory vector index never receives these records.

## Expansion plan for the supplied sources

| Group | Available now | Next integration |
|---|---|---|
| PubMed and Europe PMC | Live literature search and optional abstract comparison | Add pagination, DOI and PMID reconciliation across runs, version checks and permitted full text via [PMC supported services](https://pmc.ncbi.nlm.nih.gov/tools/openftlist/). |
| ClinicalTrials.gov and WHO ICTRP | Live US registry search and external WHO portal | Link registrations and publications by trial ID. Preserve registry status and dates separately from published outcomes. |
| NERD and local theses | Local JSON catalogue and external portal | Seek authorisation for indexing, excerpts, retention, withdrawals and provider processing. Separate institution from study site and distinguish metadata, abstracts and full text. |
| IEEE Xplore, Cochrane, TRIP, Scopus | External discovery links | Evaluate approved metadata, search and citation agreements individually. Follow [IEEE API terms](https://developer.ieee.org/apps/tos). |
| PhysioNet, MIMIC, TCIA, OpenNeuro, NIH Chest X-ray | External dataset discovery links | Catalogue dataset descriptors, access conditions, populations and reuse restrictions. Keep controlled data outside the literature pipeline. |
| WHO Global Health Observatory and IHME GBD | External statistics links | Query indicators with units, year, denominator, geography and uncertainty. Compare research coverage with burden only after reconciling definitions. |
| Human Protein Atlas, BioStudies and Zenodo | External resource links | Track accession, version, licence and relationships between datasets and papers. |
| Zotero and SciSpace | RIS file export and external links | Evaluate authorised reference sync and optional reading tools. Preserve original publications as evidence. |

## Study comparison

1. In Project full text select a project and expand **Compare studies and assess evidence**. Choose 2–8 indexed papers and specify one research question with a population, comparison and outcome where applicable. Check for multiple reports of the same cohort. Selection is manual. The question scopes assessments and does not filter excerpts.
2. Compare the 12 rows against the original articles. English rules pick one candidate excerpt per field from indexed prose using word patterns, section headings and first-person cues. A number can describe a subgroup. A passage can be truncated or describe earlier work. Check tables, units, direction of effect, eligibility criteria and confidence intervals manually. A missing match says nothing about whether the authors reported a field.
3. Expand a gap question to check supporting quotations. A limitation or future-work marker must occur alongside a theme in the same candidate sentence. The engine counts each paper once per theme, including single-paper leads. Check negation and whether proposed follow-up work has already been completed. Search for counterexamples before drawing conclusions.
4. A project member with the research_reviewer or expert role can expand **Record an assessment**. Select a supporting excerpt and explain each judgment, citing additional pages in the rationale. With no detected excerpts the screen leaves the paper ungraded. The API checks quote membership, not interpretation.
5. Save the comparison to create a Workbench item. A reviewer can separately appraise the proposed gap. Download JSON for the current report. Quotes, rights, versions and reviewer notes in saved history persist after withdrawal. Confirm sharing permissions before saving or distributing. A new assessment does not modify an earlier snapshot.

### MedIntel concern v1

| Domain | What to check |
| --- | --- |
| Bias | Selection, allocation, confounding, missing data and selective reporting |
| Directness | Fit to the question's population, intervention, comparator and outcome |
| Precision | Sample size, event counts and uncertainty relative to the decision threshold |
| Measurement | Outcome definition, reliability, timing and ascertainment |

Use low for minimal concern, some for a plausible issue, high for a major threat and unclear when information is insufficient. Any high rating yields high concern. Otherwise any unclear yields incomplete, then any some yields some concerns. Only four low ratings yield low concern. The latest assessment per reviewer appears for the exact trimmed question, paper ID and SHA-256 within the project. Earlier ratings remain in project history. Resolve disagreement by reviewing the originals together.

This experimental rubric screens individual studies. Formal [GRADE certainty assessment](https://www.cochrane.org/authors/handbooks-and-manuals/handbook/current/chapter-14) evaluates a body of evidence per outcome. MedIntel does not pool effects, certify novelty or change regulatory source approvals.

The authenticated API uses POST `/api/discovery/fulltext/{project_id}/compare` with `question`, `papers` (id and sha256 pairs from inventory) and optional `save`. POST `/api/discovery/fulltext/{project_id}/grades` takes one id, sha256, question, chunk, quote, rationale and the four domain ratings. Both run locally.

## Before claiming a research gap

Build a saved multi-library protocol with synonyms, inclusion rules, dates and deduplication. Track reasons for exclusion and distinguish missing access from missing evidence. Have reviewers independently assess study design, bias and directness. Validate retrieval against librarian-curated known studies and measure missed studies, unsupported claims, false gaps and reviewer disagreement. For larger licensed collections, add queued ingestion, approximate nearest-neighbour search and automatic publisher withdrawal monitoring. This pilot uses live retrieval and a bounded sample. It cannot establish novelty or national research coverage.
