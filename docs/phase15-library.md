# Research library snapshot

Historical Phase 15 snapshot. The [Phase 16 update](phase16.md) added cloud retrieval for one selected passage from each local supplement article. The following describes Phase 15 access levels. In [the library](https://medintel.dev/library), select **Evidence access** to distinguish them.

| Collection | Articles | Searchable material |
| --- | ---: | --- |
| Workspace full text | 2,800 | Existing indexed passages and cloud workspace answers |
| Local full-text index | 7,200 | SQLite FTS5 section search locally, selected body keywords on the public website |
| Discovery only | 15,000 | Citation metadata and titles |

The local supplement is lexical. It does not add vectors or passages to the hosted answer engine. A hit can be background discussion. Use the PMCID to check the original paper, licence, tables and cited claim.

## Restore and query

From the repository root with Python dependencies installed, run these commands. Restoration requires network access and writes the article sections only to ignored local storage under `data/health-fulltext`.

```sh
python scripts/check_health_release.py
python -m scripts.health_fulltext --restore
python -m scripts.health_fulltext --search "prosthesis rehabilitation"
```

The first check is offline. The second fetches PMC open-access status and XML, checks identifiers, licensing and the published hashes, and resumes from committed rows. Downloads can take time. Keep local source attributions with excerpts. Only use the snapshot for exploratory work. Article status, corrections and licence terms can change. Recheck them before using an article as evidence. Restore to a clean directory to recheck all entries. If a record has changed, hold it for review and regenerate affected indexes rather than bypassing the checks.

## Preparing a new release

1. Preserve the frozen review sample. Work on a branch. Adjust the collection target and topic quotas in `scripts/health_discovery.py` for future additions and run `python -m scripts.health_discovery`. The regional flag reflects search terms only. It does not establish a study site.
2. Use `python -m scripts.health_fulltext --target 7200` in an empty supplement directory to select eligible articles from the candidate pool. This is a fresh selection. For the pinned snapshot use the restore command instead. Sampling order and availability affect selection. The full-text sample is not a representative prevalence study.
3. Run `python -m scripts.health_release --expected 7200` and inspect receipt changes. Each hash identifies the original article XML. The term export omits abstracts, uses repeated words shared by at least three articles and retains up to twelve weighted terms per article. No article bodies are committed.
4. Run the offline release check, update expected counts for an intentional change, test the library filters, and submit the provenance diff. Include a limitations statement in any publication.

See the [regulatory review protocol](phase15-validation.md) for the distinct evaluation workflow.
