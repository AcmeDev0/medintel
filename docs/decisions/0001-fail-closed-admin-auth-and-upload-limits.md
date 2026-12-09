# ADR 0001: Fail-Closed Admin Authentication and Corpus Upload Controls

- **Date:** 2026-12-09
- **Status:** Accepted

## Context
The initial prototype exposed `POST /api/documents/upload` and `POST /api/documents/reindex` without authentication, file-size bounds, content validation, or rate limits, and configured `CORSMiddleware` with `allow_origins=["*"]` and `allow_credentials=True`.

## Decision
1. **Fail-closed admin API key:** Both write endpoints require `X-API-Key` or `Authorization: Bearer <token>` verified via `hmac.compare_digest` against `ADMIN_API_KEY`. When `ADMIN_API_KEY` is unset or still a placeholder, write endpoints return HTTP `503` instead of failing open.
2. **Bounded, validated uploads:** Requests are capped at `MAX_UPLOAD_FILES` (default 5) and `MAX_UPLOAD_FILE_BYTES` (default 10 MB per file), filenames are stripped to safe basenames, `.pdf` uploads must carry a `%PDF-` header, and `.txt`/`.md` uploads must be valid UTF-8 without null bytes.
3. **Restricted CORS & single-process rate limiting:** CORS defaults to explicit localhost origins with `allow_credentials=False`. An in-memory sliding-window limiter caps per-IP request rates on chat, classification, and admin routes (to be moved behind a shared store or reverse proxy when scaling past one worker).

## Consequences
- Unauthenticated callers can no longer poison the corpus or trigger unbounded Gemini embedding costs.
- Operators must provision `ADMIN_API_KEY` in the runtime secret store before using upload/reindex endpoints.
