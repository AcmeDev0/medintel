"""Deterministic, page-scoped quote checks; text matches do not prove applicability."""

import hashlib
import io
import unicodedata
from pathlib import Path

from pypdf import PdfReader

from app.config import settings
from app.corpus import file_hash, read_manifest


def normalize(text: str) -> str:
    # Preserve punctuation, case and negation; only normalize Unicode and whitespace.
    return " ".join(unicodedata.normalize("NFKC", text).split())


def check_source(source: dict | None) -> dict:
    result = {"quote_matched": False, "approval_allowed": False,
              "method": "nfkc_whitespace_exact_page_v1", "page": None,
              "reason": "no_source", "document_eligible": False}
    if not source:
        return result
    try:
        entries = {entry.doc_id: entry for entry in read_manifest()}
        entry = entries.get(source["doc_id"])
        if entry is None:
            return {**result, "reason": "source_not_registered"}
        manifest_hash = file_hash(Path(settings.CORPUS_MANIFEST))
        result.update(manifest_hash=manifest_hash, document_eligible=entry.eligible())
        if source.get("manifest_hash") != manifest_hash or source.get("sha256") != entry.sha256:
            return {**result, "reason": "source_changed_since_linked"}
        path = entry.resolve_file(Path(settings.CORPUS_ROOT))
        if not path.is_file():
            return {**result, "reason": "source_file_missing"}
        if path.stat().st_size > 20 * 1024 * 1024:
            return {**result, "reason": "source_too_large"}
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != entry.sha256:
            return {**result, "reason": "integrity_mismatch"}
        page = source.get("page")
        if not isinstance(page, int) or isinstance(page, bool) or page < 1:
            return {**result, "reason": "page_required"}
        result["page"] = page
        if path.suffix.lower() == ".pdf":
            reader = PdfReader(io.BytesIO(raw))
            if reader.is_encrypted:
                return {**result, "reason": "encrypted_pdf"}
            if page > len(reader.pages):
                return {**result, "reason": "page_out_of_range"}
            text = reader.pages[page - 1].extract_text() or ""
        elif path.suffix.lower() in {".txt", ".md"}:
            if page != 1:
                return {**result, "reason": "page_out_of_range"}
            text = raw.decode("utf-8-sig")
        else:
            return {**result, "reason": "unsupported_format"}
        excerpt = normalize(source.get("excerpt", ""))
        if not normalize(text):
            return {**result, "reason": "no_extractable_text"}
        if not excerpt or excerpt not in normalize(text):
            return {**result, "reason": "quote_not_found_on_page"}
        return {**result, "quote_matched": True, "approval_allowed": entry.eligible(),
                "reason": "quote_matched" if entry.eligible() else "document_requires_review"}
    except (OSError, ValueError, KeyError):
        return {**result, "reason": "source_unavailable"}
    except Exception:
        # Parser failures must not expose file contents or become approval.
        return {**result, "reason": "extraction_failed"}
