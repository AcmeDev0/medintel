# ADR 0004: gate answers on the reviewed source registry

Date: 2026-12-15. Status: accepted for the prototype foundation.

## Context

Downloads in `corpus/raw` were disconnected from ingestion. Unregistered uploads had unknown status, but any retrieved passage could reach the model. Empty retrieval still invoked generation. Device classification depended on a prompt rather than reviewed classification rules.

## Decision

Use a typed CSV manifest with provenance, integrity, legal/publication status and human-review fields. A download starts pending with unknown status. A verified record needs a named reviewer and review date. In-force records require an effective date; published guidance is a distinct status, not an assertion that it is binding law.

Only reviewed, date-eligible, intact PDF/text sources can support answers. Pending uploads may be indexed for compatibility but retrieval excludes them. Retrieval must match eligible document IDs and the current manifest hash. Changes to the manifest invalidate old evidence until re-indexing. No eligible evidence means an explicit abstention without provider calls.

Classifications remain unavailable until an independently tested rules engine and reviewed rules are implemented. Chat source cards show original source links, status, jurisdiction and review date. Retrieved passages remain untrusted input.

Preserve old vector records until replacement inserts succeed. Integrity/extraction failures for approved sources stop before opening the vector store. This protects against accidental loss, but a transactional index generation/swap is still needed for production.

## Consequences

The current eight candidates support no regulatory answers until reviewed. This deliberately makes the prototype less permissive. Repository clones can inspect the manifest without redistributing raw PDFs; ingestion requires approved source files mounted under `CORPUS_ROOT`.

The gate is not claim-level verification. It does not establish relevance, legal applicability or factual correctness of generated text. Human approval is trusted administrative input, not cryptographically attested. Status review can become stale and will need a refresh policy. An entire manifest version rebuild is simple and conservative but expensive at larger scale. These limitations are tracked in the delivery plan.
