# MedIntel Research Explorer

Research Explorer helps students and investigators decide which question to pursue. Evidence Workbench records how a team supports a project claim and who reviewed it. Both use the same accounts, project permissions and audit history.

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

## Before claiming a research gap

Build a saved multi-library protocol with synonyms, inclusion rules, dates and deduplication. Track reasons for exclusion and distinguish missing access from missing evidence. Have reviewers independently assess study design, bias and directness. Validate retrieval against librarian-curated known studies and measure missed studies, unsupported claims, false gaps and reviewer disagreement. For larger licensed collections, add queued ingestion, passage locators, keyword and vector retrieval with reranking, and source withdrawal propagation. This pilot uses live retrieval and a bounded sample. It cannot establish novelty or national research coverage.
