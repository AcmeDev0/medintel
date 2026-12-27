"""
MedIntel AI — Document Management and Ingestion API.
Supports listing regulatory documents, authenticated uploads, and re-indexing.
"""

import logging
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile

from app.config import settings
from app.corpus import corpus_report
from app.security import rate_limit, require_admin_api_key, validate_and_read_upload
from app.services.rag_engine import rag_engine

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/corpus")
def inspect_corpus():
    """Read-only provenance and review inventory, without exposing filesystem paths."""
    try:
        return corpus_report()
    except (ValueError, OSError):
        raise HTTPException(status_code=503, detail="Corpus registry is unavailable or invalid.") from None


@router.get("/documents", dependencies=[
    Depends(rate_limit("admin", lambda: settings.RATE_LIMIT_ADMIN_PER_MINUTE)),
    Depends(require_admin_api_key),
])
def list_documents():
    """List all regulatory documents in the documents directory and vector store stats."""
    docs_path = Path(settings.DOCS_DIR)
    files = []
    for f in sorted(docs_path.rglob("*")):
        if f.is_file() and f.suffix.lower() in {".pdf", ".txt", ".md"}:
            files.append({
                "name": f.name,
                "size_bytes": f.stat().st_size,
                "extension": f.suffix.lower(),
                "relative_path": str(f.relative_to(docs_path)),
            })

    stats = rag_engine.get_collection_stats()

    return {
        "total_documents": len(files),
        "documents": files,
        "vector_store_stats": stats,
    }


def _execute_ingestion() -> None:
    """Execute ingestion in background."""
    from app.ingest import run_ingestion

    try:
        run_ingestion()
    except Exception:
        logger.exception("Background ingestion failed")


@router.post(
    "/documents/upload",
    dependencies=[
        Depends(require_admin_api_key),
        Depends(rate_limit("admin", lambda: settings.RATE_LIMIT_ADMIN_PER_MINUTE)),
    ],
)
async def upload_documents(
    background_tasks: BackgroundTasks,
    files: list[UploadFile] = File(...),
):
    """
    Upload one or more regulatory documents (PDF, TXT, MD)
    and schedule idempotent ingestion into ChromaDB.
    """
    if not files:
        raise HTTPException(status_code=400, detail="At least one file is required.")
    if len(files) > settings.MAX_UPLOAD_FILES:
        raise HTTPException(
            status_code=400,
            detail=f"Maximum {settings.MAX_UPLOAD_FILES} files allowed per request.",
        )

    validated: list[tuple[str, bytes]] = []
    for file in files:
        validated.append(await validate_and_read_upload(file))

    docs_path = Path(settings.DOCS_DIR)
    docs_path.mkdir(parents=True, exist_ok=True)

    saved_files = []
    for safe_name, payload in validated:
        target_file = docs_path / safe_name
        target_file.write_bytes(payload)
        saved_files.append(safe_name)

    background_tasks.add_task(_execute_ingestion)

    return {
        "status": "success",
        "message": (
            f"Successfully uploaded {len(saved_files)} document(s). "
            "Indexing has been scheduled. Uploaded files remain unreviewed and cannot "
            "support answers until registered, reviewed, and re-indexed."
        ),
        "uploaded_files": saved_files,
    }


@router.post(
    "/documents/reindex",
    dependencies=[
        Depends(require_admin_api_key),
        Depends(rate_limit("admin", lambda: settings.RATE_LIMIT_ADMIN_PER_MINUTE)),
    ],
)
async def reindex_documents(background_tasks: BackgroundTasks):
    """Trigger a manual re-index of all documents in the documents directory."""
    background_tasks.add_task(_execute_ingestion)
    return {
        "status": "success",
        "message": "Re-indexing started in background.",
    }
