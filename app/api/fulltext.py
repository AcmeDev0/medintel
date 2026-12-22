"""Project-scoped full text. No connection to the regulatory library."""
import hashlib
from pathlib import Path

from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile
from pydantic import Field, HttpUrl
from starlette.concurrency import run_in_threadpool

from app import accounts, workbench
from app.api.discovery import authorize, generate
from app.config import settings
from app.security import rate_limit, validate_and_read_upload
from app.services.research_index import IndexConflict, ResearchIndex, encoder

router = APIRouter(prefix="/discovery/fulltext", dependencies=[
    Depends(rate_limit("fulltext", lambda: settings.RATE_LIMIT_CHAT_PER_MINUTE)),
    Depends(accounts.authenticate),
])


class Question(workbench.InputModel):
    query: str = Field(min_length=2, max_length=500)
    synthesize: bool = False
    save: bool = False


class Version(workbench.InputModel):
    id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,80}$")
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


def access(project_id, owner=False):
    with workbench.database() as db:
        authorize(db, project_id)
        if owner and not db.execute(
            "SELECT 1 FROM members WHERE project_id=? AND username=? AND access='owner'",
            (project_id, workbench.identity()),
        ).fetchone():
            raise HTTPException(403, "Only the project owner can manage full text.")


def library(project_id, owner=False):
    access(project_id, owner)
    path = Path(settings.RESEARCH_INDEX_DIR) / (hashlib.sha256(project_id.encode()).hexdigest() + ".sqlite3")
    try:
        model = encoder(settings.RESEARCH_MODEL_DIR)
    except Exception:
        raise HTTPException(503, "Local research model unavailable. Run python -m scripts.setup_research_model.") from None
    try:
        return ResearchIndex(path, model)
    except IndexConflict as exc:
        raise HTTPException(409, str(exc)) from None


@router.get("/{project_id}")
def inventory(project_id: str):
    return {"documents": library(project_id).inventory()}


@router.post("/{project_id}/documents")
async def upload(project_id: str, file: UploadFile, paper_id: str = Form(pattern=r"^[A-Za-z0-9_-]{1,80}$"),
                 title: str = Form(min_length=3, max_length=300), url: HttpUrl = Form(),
                 rights: str = Form(min_length=5, max_length=500), permitted: bool = Form(False),
                 allow_ai: bool = Form(False), previous: str = Form("", pattern=r"^$|^[a-f0-9]{64}$")):
    if not permitted or len(rights.strip()) < 5 or len(title.strip()) < 3:
        raise HTTPException(422, "Confirm permission to index and share with this project.")
    index = await run_in_threadpool(library, project_id, True)
    filename, raw = await validate_and_read_upload(file)
    metadata = {"title": title.strip(), "url": str(url), "rights": rights.strip(),
                "allow_ai": allow_ai, "owner": workbench.identity()}
    try:
        return await run_in_threadpool(index.ingest, paper_id, raw, Path(filename).suffix.lower(),
                                       metadata, previous or None)
    except IndexConflict as exc:
        raise HTTPException(409, str(exc)) from None
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None


@router.post("/{project_id}/withdraw")
def withdraw(project_id: str, version: Version):
    try:
        library(project_id, True).withdraw(version.id, version.sha256)
    except IndexConflict as exc:
        raise HTTPException(409, str(exc)) from None
    return {"withdrawn": version.id}


@router.post("/{project_id}/ask")
def ask(project_id: str, data: Question):
    index = library(project_id)
    try:
        hits = index.search(data.query)
    except ValueError:
        raise HTTPException(422, "Supply a searchable question.") from None
    for h in hits:
        h["locator"] = f"{h['id']} · p. {h['page']} · passage {h['chunk']}"
    allowed = [{**h, "abstract": h["text"]} for h in hits if h["allow_ai"]][:6]
    state = "Retrieval only." if hits else "No matching passages. Try different terms or add sources."
    claims = []
    access(project_id)
    if hits and data.synthesize:
        if not allowed:
            state = "No matching passages permit AI processing."
        elif not settings.gemini_key_configured:
            state = "Gemini is not configured. Showing retrieved passages."
        else:
            try:
                claims = generate(data.query, allowed)
                state = "Quotations matched. Interpretation needs review." if claims else "Insufficient verified quotations."
            except Exception:
                state = "AI unavailable. Showing retrieved passages."
    result = {"query": data.query, "hits": hits, "claims": claims, "state": state,
              "embedding": index.model.name, "model": settings.GEMINI_MODEL if claims else None}
    if data.save:
        with workbench.database() as db:
            authorize(db, project_id)
            item = workbench.insert_item(db, project_id, workbench.ItemInput(
                title=("Full-text review · " + data.query)[:160],
                requested_evidence="Check retrieved pages and limitations against originals. Assess the search scope.",
            ), workbench.identity())
            snapshot = {k: v for k, v in result.items() if k != "hits"}
            snapshot.update(item_id=item["id"], library="Project full text", at=workbench.now(),
                            sample=len(hits), question=data.query,
                            records=[{k: v for k, v in h.items() if k != "text"} for h in hits])
            workbench.event(db, project_id, "literature_search", workbench.identity(), None, snapshot)
            result["item_id"] = item["id"]
    return result
