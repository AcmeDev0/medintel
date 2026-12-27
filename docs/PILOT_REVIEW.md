# Phase 10A–10D · Independent evaluation

Open [Expert evaluation](http://127.0.0.1:8000/research#pilot) on the local server. Choose a dedicated project. The first exercise concerns neonatal phototherapy in Nigeria. The [initial protocol](PHASE10_PILOT.md) and [machine results](phase10-results.json) separate development tests from pending human assessments.

## What changed in retrieval

The shared catalogue now expands selected medical expressions at retrieval time, searches phrases alongside individual words, weighs concept coverage in titles and passages, and returns one passage per article. Related terms help find candidates. They do not change the source or establish clinical equivalence. Private project retrieval keeps its previous behavior.

In the earlier [development run](phase9-results.json), the newborn query retrieved general jaundice care and screening. The mammography results included two passages from the same review. The revised search placed all ten designated papers first. These questions informed tuning. They cannot estimate general performance.

## Pilot setup

1. Restore the [2,500-paper library](AFRICAN_RESEARCH.md). Run `python -m scripts.evaluate_pilot` once with the local model. The script saves a fixed pool of source references to `data/africa-library/pilot.json`. It runs offline. Keep the source XML, database, packet and workbench backup together. A changed packet gets a new review history. Preserve prior packets to inspect earlier decisions.
2. Use a dedicated project containing only published research. The administrator provisions individual accounts in Evidence Workbench using a strong private ADMIN_API_KEY. The project owner adds each named reviewer as an editor. Use the research_reviewer role for literature reviewers. Membership gives access to other material in that project too. Do not grant unrelated project access. Keep the local interface on loopback.
3. Pair a neonatal specialist familiar with Nigerian facilities with an evidence synthesis researcher. Have a third independent reviewer available for disputes. For other domains select relevant subject specialists. Verify credentials and conflicts outside the software. Separate account keys cannot establish real-world independence. Keep packet files and development answers away from raters.
4. Each reviewer records population, intervention, location and outcome criteria before the dashboard releases cases. The criteria are locked per account and project for this packet. Submit ratings independently. The first two users cannot rate the same case twice or decide its dispute. A third reviewer can adjudicate conflicting or uncertain ratings. A third uncertain rating stays unresolved. Assign actual reviewers before starting. No ratings are supplied by MedIntel.
5. Verify each decision against the linked original and copy an exact excerpt from the selected passage. Explain the location and any limitation. Section navigation changes the displayed excerpts. Save each decision before changing cases. Decisions are permanent. If criteria must change, use a fresh project and document the reason.

## First exercise

The five candidates come from the neonatal domain, a full-text phototherapy term match and a Nigerian country mention in a title, abstract or methods section. Check facility names, actual recruitment and data collection. Separate trial or cohort locations from background citations, author addresses, reviews and reuse of an external dataset. For multisite work determine whether results specific to Nigeria can be identified.

Independently classify the paper's phototherapy scope as evaluated, availability, incidental or uncertain. Only confirmed study sites contribute to the resolved Nigeria scope totals. A paper about availability does not establish treatment effectiveness. An unresolved paper does not count as a negative. The initial five candidates exclude papers outside this search definition. Extend the search across other domains, local journals, registries and alternative terminology before proposing a research gap.

## Review queues

- **Study locations** contains 100 paper–country pairs, ten with and ten without a methods flag per domain. The five initial candidates take priority. Remaining cases use deterministic sampling by document digest. Unflagged cases favour mentions outside methods, then a fallback country. The predicted label is hidden. Record site only for actual recruitment or data collection. Verify difficult negatives against the original paper. Precision and recall describe this enriched pool only.
- **Draft claims and citations** contains five preliminary statements tied to specific passages, one per initial candidate. Check direct support, missing qualifications, contradictions and unsupported claims. Each passage hash, document version and excerpt is checked. The check verifies provenance. It cannot determine whether a statement is true.
- **Phase 9 passages** contains the original 50 question–passage pairs for independent assessment. Relevant requires direct evidence addressing the question, even when results are negative. Use irrelevant for incidental matches, uncertain for insufficient context.
- **100 research questions** uses [20 drafted questions per domain](../corpus/pilot-questions.txt). These were written separately from the ten tuning targets by the assistant. They await independent expert approval. Freeze an externally authored set for any release decision. Questions 19 and 20 per domain are out-of-period controls. Positive ratings on these controls require investigation. Search returns candidate passages and does not generate clinical answers.

The comparison pools five distinct-paper results from keyword BM25 and five from enhanced hybrid retrieval per question. Identical question–passage pairs are reviewed once. The dashboard hides system identities and order during review. Both systems use the same complete-case denominator. Precision at five counts relevant passages divided by five per scored question. Success at five measures the proportion with at least one relevant hit. Controls are separate. The summary download includes results by domain and the packet fingerprint. Pending and disputed cases remain visible. No automatic endorsement follows from these metrics.

## Storage and release limits

SQLite upgrades to schema 3 at first use. Back up a stopped database before upgrade. The private pilot_reviews table stores reviewer identity, packet, criteria, ordinal, timestamp, quotation and rationale. These ballots are excluded from ordinary project exports. Aggregate summaries are visible to project members. Completed cases show anonymous rationales to members. Raters should avoid personal details. For an eventual PostgreSQL migration run the schema migration before serving the new version. No cloud migration is required for local use.

This evaluation remains exploratory. Agree on numerical release thresholds with experts before opening a separate held-out set. Keep public hosting paused pending review of failures, access controls and scientific results.
