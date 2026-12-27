"""Project-scoped full text. No connection to the regulatory library."""
import hashlib
import json
from pathlib import Path
from typing import Literal

import httpx
from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile
from pydantic import Field, HttpUrl
from starlette.concurrency import run_in_threadpool

from app import accounts, imports, workbench
from app.api.discovery import authorize
from app.config import settings
from app.security import rate_limit, validate_and_read_upload
from app.services import catalogue, literature, pmc
from app.services.research_answers import generate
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
        if settings.DATABASE_URL:
            from app.services.cloud_index import CloudIndex
            return CloudIndex(project_id, model)
        return ResearchIndex(path, model)
    except IndexConflict as exc:
        raise HTTPException(409, str(exc)) from None


@router.get("/{project_id}")
def inventory(project_id: str, user=Depends(accounts.authenticate)):
    documents = library(project_id).inventory()
    with workbench.database() as db:
        authorize(db, project_id)
        owner = db.execute("SELECT access FROM members WHERE project_id=? AND username=?",
                           (project_id, workbench.identity())).fetchone()[0] == "owner"
    return {"documents": documents, "owner": owner, "can_grade": user["role"] in REVIEWERS}


@router.post("/{project_id}/documents")
async def upload(project_id: str, file: UploadFile, paper_id: str = Form(pattern=r"^[A-Za-z0-9_-]{1,80}$"),
                 title: str = Form(min_length=3, max_length=300), url: HttpUrl = Form(),
                 rights: str = Form(min_length=5, max_length=500), permitted: bool = Form(False),
                 allow_ai: bool = Form(False), previous: str = Form("", pattern=r"^$|^[a-f0-9]{64}$")):
    if not permitted or len(rights.strip()) < 5 or len(title.strip()) < 3:
        raise HTTPException(422, "Confirm permission to index and share with this project.")
    await run_in_threadpool(access, project_id, True)
    filename, raw = await validate_and_read_upload(file)
    metadata = {"title": title.strip(), "url": str(url), "rights": rights.strip(),
                "allow_ai": allow_ai, "owner": workbench.identity()}
    if settings.QUEUE_IMPORTS:
        return await run_in_threadpool(imports.enqueue, project_id, {
            "paper_id": paper_id, "suffix": Path(filename).suffix.lower(),
            "metadata": metadata, "previous": previous or None}, raw)
    index = await run_in_threadpool(library, project_id, True)
    try:
        return await run_in_threadpool(index.ingest, paper_id, raw, Path(filename).suffix.lower(),
                                       metadata, previous or None)
    except IndexConflict as exc:
        raise HTTPException(409, str(exc)) from None
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None


class ImportArticle(workbench.InputModel):
    pmcid: str = Field(pattern=r"^PMC[1-9][0-9]{0,11}$")
    allow_ai: bool = False
    from_sample: bool = False


@router.post("/{project_id}/pmc")
def import_article(project_id: str, data: ImportArticle):
    if settings.QUEUE_IMPORTS:
        access(project_id, True)
        return imports.enqueue(project_id, data.model_dump())
    index = library(project_id, True)
    try:
        raw = catalogue.source(data.pmcid) if data.from_sample else pmc.fetch(data.pmcid)
        metadata, sections = pmc.parse(raw, data.pmcid)
        metadata.update(allow_ai=data.allow_ai, owner=workbench.identity())
        access(project_id, True)
        return index.ingest(data.pmcid, raw, ".xml", metadata, sections=sections)
    except (OSError, KeyError):
        raise HTTPException(503, "Local paper unavailable.") from None
    except httpx.HTTPError:
        raise HTTPException(503, "Europe PMC full text unavailable. Check the PMCID or try later.") from None
    except IndexConflict as exc:
        raise HTTPException(409, str(exc)) from None
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None


@router.get("/{project_id}/imports/{job}")
def import_status(project_id: str, job: str):
    access(project_id, True)
    if not settings.QUEUE_IMPORTS:
        raise HTTPException(404, "Queue disabled.")
    return imports.job_status(project_id, job)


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
        location = h.get("section") or f"p. {h['page']}"
        h["locator"] = f"{h['id']} · {location} · passage {h['chunk']}"
    allowed = [h for h in hits if h["allow_ai"]][:6]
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


REVIEWERS = {"expert", "research_reviewer"}
Concern = Literal["low", "some", "high", "unclear"]


class Comparison(workbench.InputModel):
    question: str = Field(min_length=5, max_length=500)
    papers: list[Version] = Field(min_length=2, max_length=8)
    save: bool = False


class Assessment(Version):
    question: str = Field(min_length=5, max_length=500)
    bias: Concern
    directness: Concern
    precision: Concern
    measurement: Concern
    rationale: str = Field(min_length=20, max_length=2000)
    chunk: int = Field(ge=1, le=1000000)
    quote: str = Field(min_length=12, max_length=650)


def checked_paper(db, version):
    row = db.execute("SELECT metadata FROM papers WHERE id=? AND digest=?",
                     (version.id, version.sha256)).fetchone()
    if not row:
        raise HTTPException(409, "Paper missing or replaced. Refresh the project library.")
    return json.loads(row[0])


@router.post("/{project_id}/grades", status_code=201)
def assess(project_id: str, data: Assessment, user=Depends(accounts.authenticate)):
    if user["role"] not in REVIEWERS:
        raise HTTPException(403, "A named research reviewer or expert is required.")
    index = library(project_id)
    with index.connection() as papers:
        index.begin(papers, True)
        meta = checked_paper(papers, data)
        row = papers.execute("SELECT body,page FROM passages WHERE paper=? AND ordinal=?",
                             (data.id, data.chunk)).fetchone()
        if not row or data.quote not in row["body"]:
            raise HTTPException(422, "Select a quotation from the current paper.")
        record = data.model_dump()
        record.update(label=literature.grade(record), rubric="MedIntel concern v1", page=row["page"],
                      section=meta["sections"][row["page"] - 1] if meta.get("sections") else "")
        with workbench.database() as db:
            authorize(db, project_id)
            workbench.event(db, project_id, "study_graded", user["username"], None, record)
    return record


def attach_grades(db, project_id, question, records):
    latest = {}
    rows = db.execute("""SELECT payload FROM events WHERE project_id=?
                         AND json_extract(payload,'$.action')='study_graded' ORDER BY sequence""", (project_id,))
    for row in rows:
        event = json.loads(row[0])
        grade = event["after"]
        if grade["question"] == question:
            key = grade["id"], grade["sha256"]
            latest.setdefault(key, {})[event["actor"]] = dict(grade, reviewer=event["actor"], at=event["at"])
    for paper in records:
        paper["grades"] = list(latest.get((paper["id"], paper["sha256"]), {}).values())


@router.post("/{project_id}/compare")
def compare(project_id: str, data: Comparison):
    if len({v.id for v in data.papers}) != len(data.papers):
        raise HTTPException(422, "Select different papers.")
    index = library(project_id)
    records = []
    with index.connection() as papers:
        index.begin(papers)
        for version in data.papers:
            meta = checked_paper(papers, version)
            rows = papers.execute("SELECT page,ordinal,body FROM passages WHERE paper=? ORDER BY ordinal",
                                  (version.id,))
            records.append({**version.model_dump(), "title": meta["title"], "url": meta["url"],
                            "rights": meta["rights"], **literature.extract(rows, meta.get("sections"))})
    result = literature.compare(records)
    result.update(question=data.question, at=workbench.now(), sample=len(records),
                  library="Project study comparison", claims=[], query="Selected full texts")
    with index.connection() as papers:
        index.begin(papers, True)
        for version in data.papers:
            checked_paper(papers, version)
        with workbench.database() as db:
            authorize(db, project_id)
            attach_grades(db, project_id, data.question, records)
            if data.save:
                item = workbench.insert_item(db, project_id, workbench.ItemInput(
                    title=("Study comparison · " + data.question)[:160],
                    requested_evidence="Verify excerpts, study independence, applicability and search coverage.",
                ), workbench.identity())
                result["item_id"] = item["id"]
                workbench.event(db, project_id, "literature_search", workbench.identity(), None, result)
    return result
