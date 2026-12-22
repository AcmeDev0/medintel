"""Expert-only decisions over registered source versions."""
import hashlib
import io
import json
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import Field
from pypdf import PdfReader

from app import accounts, workbench
from app.config import settings
from app.corpus import fingerprint, inspect_entry, read_manifest, registry
from app.security import rate_limit

PILOT = json.loads((Path(__file__).resolve().parents[1] / "pilot.json").read_text(encoding="utf-8"))


def pilot_brief(entry):
    brief = PILOT.get(entry.doc_id)
    if brief and brief["sha256"] == entry.sha256:
        return brief
    return None


def expert(user=Depends(accounts.authenticate)):
    if user["role"] != "expert":
        raise HTTPException(403, "A named expert account is required")
    return user["username"]


router = APIRouter(prefix="/source-reviews", dependencies=[
    Depends(rate_limit("reviews", lambda: settings.RATE_LIMIT_WORKBENCH_PER_MINUTE)),
    Depends(expert),
])


class Decision(workbench.InputModel):
    revision: str = Field(pattern=r"^[0-9a-f]{64}$")
    decision: Literal["verified", "rejected", "pending"]
    status: Literal["unknown", "draft", "published", "in_force", "superseded"]
    effective_date: date | None = None
    rationale: str = Field(min_length=20, max_length=2000)
    rights: str = Field(min_length=5, max_length=500)
    original_checked: bool = False
    currency_checked: bool = False
    reuse_confirmed: bool = False


@router.get("")
def queue():
    entries, revision = registry()
    with workbench.database() as db:
        history = {}
        for doc, payload in db.execute("SELECT doc_id, payload FROM source_reviews ORDER BY seq DESC"):
            history.setdefault(doc, []).append(json.loads(payload))
    return {"revision": revision, "documents": [
        {**inspect_entry(e, Path(settings.CORPUS_ROOT)), "sha256": e.sha256,
         "licence_note": e.licence_note, "source_page": e.source_page,
         "effective_date": e.effective_date, "reviewed_by": e.reviewed_by,
         "pilot": pilot_brief(e), "history": history.get(e.doc_id, [])} for e in entries]}


@router.get("/{doc_id}/page")
def preview(doc_id: str, revision: str, page: int = Query(ge=1, le=10000)):
    entries, current = registry()
    if revision != current:
        raise HTTPException(409, "Source registry changed. Refresh the queue.")
    entry = next((e for e in entries if e.doc_id == doc_id), None)
    if not entry:
        raise HTTPException(404, "Source unavailable")
    path = entry.resolve_file(Path(settings.CORPUS_ROOT))
    if not path.is_file() or path.stat().st_size > 20 * 1024 * 1024:
        raise HTTPException(409, "Source missing or over the preview limit")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != entry.sha256:
        raise HTTPException(409, "File no longer matches the registered copy")
    try:
        if path.suffix.lower() == ".pdf":
            pdf = PdfReader(io.BytesIO(raw))
            count = len(pdf.pages)
            text = pdf.pages[page - 1].extract_text()
        elif path.suffix.lower() in {".txt", ".md"} and page == 1:
            count, text = 1, raw.decode("utf-8-sig")
        else:
            raise ValueError
    except Exception:
        raise HTTPException(422, "Cannot extract this page. Check the original.") from None
    return {"page": page, "pages": count, "text": (text or "")[:20000],
            "truncated": len(text or "") > 20000}


@router.post("/{doc_id}", status_code=201)
def review(doc_id: str, data: Decision, actor=Depends(expert)):
    with workbench.database() as db:
        _, revision = registry(db)
        if revision != data.revision:
            raise HTTPException(409, "The registry changed. Refresh before reviewing.")
        entry = next((e for e in read_manifest() if e.doc_id == doc_id), None)
        if not entry:
            raise HTTPException(404, "Source unavailable")
        info = inspect_entry(entry, Path(settings.CORPUS_ROOT))
        approved = data.decision == "verified"
        if data.status == "in_force" and not data.effective_date:
            raise HTTPException(422, "An in-force source requires an effective date.")
        if approved:
            brief = pilot_brief(entry)
            if brief and brief["hold"]:
                raise HTTPException(409, brief["hold"])
            if not all((data.original_checked, data.currency_checked, data.reuse_confirmed)):
                raise HTTPException(422, "Confirm identity, currency and reuse permissions.")
            if data.status not in {"in_force", "published"} or (
                data.effective_date and data.effective_date > date.today()
            ):
                raise HTTPException(422, "Only current published or in-force sources can be approved.")
            if info["integrity"] != "match" or not info["supported_format"]:
                raise HTTPException(409, "A matching, supported original is required.")
        fields = {"review_status": data.decision, "status": data.status,
                  "effective_date": data.effective_date.isoformat() if data.effective_date else None,
                  "reviewed_by": actor, "last_verified": date.today().isoformat() if approved else None}
        record = {**data.model_dump(mode="json"), "fields": fields, "at": workbench.now(),
                  "sha256": entry.sha256, "url": str(entry.url), "title": entry.title}
        if registry(db)[1] != revision:
            raise HTTPException(409, "The registry changed. Refresh before reviewing.")
        db.execute("INSERT INTO source_reviews(doc_id,fingerprint,payload) VALUES(?,?,?)",
                   (doc_id, fingerprint(entry), json.dumps(record)))
    return record
