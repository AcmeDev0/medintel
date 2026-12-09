"""
MedIntel AI — Security utilities.
Provides admin API-key verification, in-memory rate limiting, and upload validation.
"""

import hmac
import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable
from pathlib import Path

from fastapi import Header, HTTPException, Request, UploadFile, status

from app.config import settings

ALLOWED_UPLOAD_EXTENSIONS = {".pdf", ".txt", ".md"}
_READ_CHUNK_BYTES = 64 * 1024


def _extract_bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    parts = authorization.split(None, 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip()
    return None


async def require_admin_api_key(
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    authorization: str | None = Header(default=None),
) -> None:
    """
    Fail-closed admin authentication for corpus write endpoints.
    Accepts X-API-Key or Authorization: Bearer <token>.
    """
    if not settings.admin_key_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Write endpoints are disabled until ADMIN_API_KEY is configured.",
        )

    provided = (x_api_key or _extract_bearer_token(authorization) or "").strip()
    expected = settings.ADMIN_API_KEY.strip()

    if not provided or not hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing admin credentials.",
            headers={"WWW-Authenticate": "Bearer"},
        )


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter (single-process)."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def reset(self) -> None:
        """Clear all recorded request timestamps (useful in tests)."""
        with self._lock:
            self._hits.clear()

    def check(self, key: str, limit: int, window_seconds: int = 60) -> tuple[bool, int]:
        """Record a hit if under limit. Returns (allowed, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - window_seconds

        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= limit:
                retry_after = max(1, int(window_seconds - (now - bucket[0])) + 1)
                return False, retry_after

            bucket.append(now)
            return True, 0


rate_limiter = SlidingWindowRateLimiter()


def rate_limit(bucket: str, limit_getter: Callable[[], int], window_seconds: int = 60):
    """FastAPI dependency enforcing per-IP sliding-window rate limits."""

    async def _dependency(request: Request) -> None:
        if not settings.RATE_LIMIT_ENABLED:
            return
        limit = max(1, int(limit_getter()))
        client_ip = request.client.host if request.client else "unknown"
        key = f"{bucket}:{client_ip}"
        allowed, retry_after = rate_limiter.check(key, limit=limit, window_seconds=window_seconds)
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Please wait before retrying.",
                headers={"Retry-After": str(retry_after)},
            )

    return _dependency


def sanitize_filename(filename: str | None) -> str:
    """Extract safe basename and validate extension."""
    raw_name = (filename or "").strip()
    if not raw_name:
        raise HTTPException(status_code=400, detail="Uploaded file must have a filename.")

    safe_name = Path(raw_name.replace("\\", "/")).name
    if not safe_name or safe_name in {".", ".."} or safe_name.startswith("."):
        raise HTTPException(status_code=400, detail="Invalid filename.")

    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_UPLOAD_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format '{safe_name}'. Only PDF, TXT, and MD are allowed.",
        )
    return safe_name


async def validate_and_read_upload(
    file: UploadFile,
    max_bytes: int | None = None,
) -> tuple[str, bytes]:
    """Read an uploaded file up to max_bytes and verify basic format integrity."""
    safe_name = sanitize_filename(file.filename)
    limit = max_bytes if max_bytes is not None else settings.MAX_UPLOAD_FILE_BYTES

    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(_READ_CHUNK_BYTES)
        if not chunk:
            break
        total += len(chunk)
        if total > limit:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail=f"File '{safe_name}' exceeds maximum size of {limit} bytes.",
            )
        chunks.append(chunk)

    data = b"".join(chunks)
    if not data:
        raise HTTPException(status_code=400, detail=f"File '{safe_name}' is empty.")

    ext = Path(safe_name).suffix.lower()
    if ext == ".pdf":
        if not data.lstrip().startswith(b"%PDF-"):
            raise HTTPException(
                status_code=400,
                detail=f"File '{safe_name}' does not have a valid PDF header.",
            )
    else:
        if b"\x00" in data:
            raise HTTPException(
                status_code=400,
                detail=f"File '{safe_name}' contains binary null bytes.",
            )
        try:
            data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise HTTPException(
                status_code=400,
                detail=f"File '{safe_name}' must be valid UTF-8 text.",
            ) from exc

    return safe_name, data
