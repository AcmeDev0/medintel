# ADR 0003: Frontend HTML Sanitisation and Honest Product Copy

- **Date:** 2026-12-09
- **Status:** Accepted

## Context
The frontend interpolated Markdown-rendered LLM responses, user messages, and retrieved document excerpts directly into `innerHTML` without sanitisation. Landing, about, checklist, and classifier pages also claimed capabilities ("verifiable source citations", "refuses to hallucinate requirements", "official NAFDAC 2025 guidelines") that are not yet implemented or verified.

## Decision
1. **DOMPurify + DOM `textContent`:** Load DOMPurify on `/chat` and `/classify`, sanitize all `marked.parse(...)` HTML output (failing closed to HTML escaping if DOMPurify fails to load), and render user messages, source metadata, and checklist items via `textContent` or `escapeHtml`.
2. **Mark unverified claims honestly:** Label the landing/about/classifier/checklist views as an experimental prototype, add `verification_status="unverified_placeholder"` and `last_verified=None` to static checklists, and surface an explicit warning banner in `/checklists`.

## Consequences
- Eliminates stored/reflected XSS from poisoned documents or LLM responses.
- Aligns user-facing claims with verified system behaviour ahead of Step 2 corpus work and Step 4 benchmark evaluation.
