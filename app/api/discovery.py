"""Bounded research retrieval. The guidance index never receives discovery results."""
import hashlib
import json
import re
import sqlite3
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from typing import Annotated, Literal

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field, field_validator

from app import accounts, research, workbench
from app.config import settings
from app.security import rate_limit
from app.services import catalogue, planning, regions, validation
from app.services.research_answers import generate

router = APIRouter(prefix="/discovery", dependencies=[
    Depends(rate_limit("discovery", lambda: settings.RATE_LIMIT_CHAT_PER_MINUTE)),
    Depends(accounts.authenticate),
])
ENDPOINT = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"


class CatalogueQuery(workbench.InputModel):
    query: str = Field(min_length=2, max_length=300, pattern=r"\w")
    domain: str = Field(default="", max_length=20)


@router.get("/catalogue")
def catalogue_summary():
    try:
        return {"domains": catalogue.Catalogue().summary()}
    except (OSError, ValueError, sqlite3.Error, KeyError, RuntimeError):
        raise HTTPException(503, "Local research sample unavailable. Check the index and model.") from None


@router.post("/catalogue")
def catalogue_search(data: CatalogueQuery):
    if data.domain and data.domain not in catalogue.LABELS:
        raise HTTPException(422, "Unknown research domain.")
    try:
        return {"hits": catalogue.Catalogue(data.domain).search(data.query)}
    except (OSError, ValueError, sqlite3.Error, KeyError, RuntimeError):
        raise HTTPException(503, "Local research sample unavailable. Check the index and model.") from None


class RegionalQuery(workbench.InputModel):
    keywords: str = Field(default="", max_length=180, pattern=r"^[\w ,'-]*$")
    domain: str = Field(default="", max_length=20)
    country: str = Field(default="", max_length=60)
    methods: bool = False
    offset: int = Field(default=0, ge=0, le=2500)


@router.post("/regions")
def regional_coverage(data: RegionalQuery):
    if ((data.country and data.country not in regions.COUNTRIES)
            or (data.domain and data.domain not in catalogue.LABELS)):
        raise HTTPException(422, "Choose a listed country or research domain.")
    terms = keywords(data.keywords) if data.keywords.strip() else []
    try:
        ids, _ = catalogue.Catalogue().matching(terms)
        rows = catalogue.checked_manifest()
        return regions.summarize(rows, regions.read_signals(rows), ids, data.country,
                                 data.methods, data.domain, data.offset)
    except (OSError, ValueError, sqlite3.Error, KeyError, RuntimeError):
        raise HTTPException(503, "Regional data unavailable. Rebuild the regional index.") from None


class Search(workbench.InputModel):
    keywords: str = Field(min_length=2, max_length=180, pattern=r"^[\w ,'-]+$")
    focus: str = Field(default="", max_length=100)
    library: Literal["pubmed", "europe", "trials", "local"]
    question: str = Field(default="", max_length=500)
    synthesize: bool = False
    project_id: str = Field(default="", max_length=64)


def pubmed(terms, broad=False, *, keep_duplicates=False):
    query = ("" if broad else "SRC:MED AND ") + " AND ".join(f'"{word}"' for word in terms)
    try:
        with httpx.stream("GET", ENDPOINT, params={
            "query": query, "format": "json", "resultType": "core", "pageSize": 25,
        }, timeout=15) as response:
            response.raise_for_status()
            raw = bytearray()
            for chunk in response.iter_bytes():
                raw.extend(chunk)
                if len(raw) > 5_000_000:
                    raise ValueError
        data = json.loads(raw)
        total = int(data["hitCount"])
        rows = data["resultList"]["result"]
        if not isinstance(rows, list) or (total and not rows):
            raise ValueError
        records = []
        seen = set()
        for row in rows[:25]:
            pmid = str(row.get("pmid") or row.get("id", ""))
            doi = (row.get("doi") or "").lower()
            types = (row.get("pubTypeList") or {}).get("pubType", [])
            provider = row.get("source", "")
            if provider == "MED" and re.fullmatch(r"[0-9]+", pmid):
                record_id = "PMID " + pmid
                url = f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"
            elif broad and re.fullmatch(r"[A-Z]+", provider) and re.fullmatch(r"[a-zA-Z0-9_.-]+", str(row.get("id", ""))):
                pmid = provider + ":" + str(row["id"])
                record_id = pmid
                url = f"https://europepmc.org/article/{provider}/{row['id']}"
            else:
                continue
            if not row.get("title") or (not keep_duplicates and (pmid in seen or (doi and doi in seen))):
                continue
            seen.update([pmid, doi])
            licence = (row.get("license") or "").lower()
            excluded = any("retract" in t.lower() or "erratum" in t.lower() for t in types)
            abstract = (row.get("abstractText") or "") if licence in {"cc by", "cc0"} and not excluded else ""
            records.append({
                "id": record_id, "pmcid": row.get("pmcid", ""), "title": row["title"], "year": row.get("pubYear", "Unknown"),
                "url": url, "doi": doi,
                "authors": (row.get("authorString") or "")[:300],
                "kind": ", ".join(types[:3]) or "Unknown", "license": licence or "Unspecified",
                "abstract": abstract[:5000], "excluded": excluded,
            })
        if total and not records:
            raise ValueError
        return records, total, query
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
        raise HTTPException(503, "Europe PMC search failed. Retry before interpreting coverage.") from None


def trials(terms):
    query = " AND ".join(f'"{word}"' for word in terms)
    try:
        response = httpx.get("https://clinicaltrials.gov/api/v2/studies", params={
            "query.term": query, "pageSize": 25, "countTotal": "true",
            "fields": "NCTId,BriefTitle,OverallStatus,StudyType,StartDate,HasResults,LocationCountry",
        }, timeout=15)
        response.raise_for_status()
        data = response.json()
        total = int(data["totalCount"])
        records = []
        for row in data["studies"][:25]:
            protocol = row["protocolSection"]
            identity = protocol["identificationModule"]
            nct = identity["nctId"]
            if not re.fullmatch(r"NCT[0-9]{8}", nct):
                continue
            status = protocol.get("statusModule", {})
            kind = protocol.get("designModule", {}).get("studyType", "Unknown type")
            locations = protocol.get("contactsLocationsModule", {}).get("locations", [])
            countries = sorted({loc["country"] for loc in locations if loc.get("country")})
            records.append({"countries": countries, "id": nct, "title": identity["briefTitle"],
                            "year": status.get("startDateStruct", {}).get("date", "Unknown").split("-")[0],
                            "kind": kind + " · " + status.get("overallStatus", "Unknown status"),
                            "url": "https://clinicaltrials.gov/study/" + nct,
                            "authors": "Results posted" if row.get("hasResults") else "No posted results indicated",
                            "license": "Trial registration", "excluded": False, "abstract": ""})
        if total and not records:
            raise ValueError
        return records, total, query
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
        raise HTTPException(503, "Trial registry unavailable. Retry before interpreting coverage.") from None


def authorize(db, project_id):
    try:
        workbench.require_project(db, project_id)
    except workbench.MissingRecord:
        raise HTTPException(404, "Project unavailable") from None


def keywords(text):
    terms = list(dict.fromkeys(re.findall(r"[\w]+(?:[-'][\w]+)*", text.casefold())))
    if not 1 <= len(terms) <= 12:
        raise HTTPException(422, "Enter one to twelve subject keywords.")
    return terms


@router.post("/search")
def search(data: Search):
    terms = keywords(data.keywords)
    if data.project_id:
        with workbench.database() as db:
            authorize(db, data.project_id)
    if data.library in {"pubmed", "europe"}:
        records, total, query = pubmed(terms, data.library == "europe")
        label = "PubMed via Europe PMC" if data.library == "pubmed" else "Europe PMC"
    elif data.library == "trials":
        records, total, query = trials(terms)
        label = "ClinicalTrials.gov · start years"
    else:
        try:
            local = research.catalogue()
        except (OSError, ValueError):
            raise HTTPException(503, "Local collection unavailable.") from None
        label = ("Synthetic · " if local["synthetic"] else "") + local["name"]
        query = " AND ".join(terms)
        matches = [s for s in local["records"] if all(
            word in " ".join(str(v) for v in s.values()).casefold() for word in terms)]
        total = len(matches)
        records = [{**s, "kind": s["method"], "authors": s["institution"], "license": "Local display only",
                    "excluded": False} for s in matches[:25]]
    usable = [r for r in records if not r["excluded"]]
    focus = data.focus.casefold()
    for r in records:
        r["mentions"] = bool(focus and focus in (r["title"] + " " + r["abstract"]).casefold())
    sources = sorted([r for r in usable if r["abstract"]], key=lambda r: not r["mentions"])[:6]
    claims, state = [], "off"
    if data.synthesize:
        if data.library not in {"pubmed", "europe"} or not sources:
            state = "No eligible external abstracts. Search results remain available."
        elif not settings.gemini_key_configured:
            state = "AI is not configured. Search results remain available."
        else:
            try:
                claims = generate(data.question or data.keywords, sources)
                state = "Excerpts matched. Expert interpretation pending." if claims else "Insufficient verified excerpts."
            except Exception:
                state = "AI service unavailable. Search results remain available."
    for r in records:
        abstract = r.pop("abstract")
        r["abstract_hash"] = hashlib.sha256(abstract.encode()).hexdigest() if abstract else ""
        r["excerpt"] = abstract[:450] if data.library == "local" else " ".join(abstract.split()[:22])
    result = {"synthetic": data.library == "local" and local["synthetic"], "library": label, "query": query, "at": workbench.now(), "total": total,
              "question": data.question, "focus": data.focus, "sample": len(usable),
              "mentions": sum(r["mentions"] for r in usable), "abstracts": sum(bool(r["excerpt"]) for r in usable),
              "years": dict(Counter(str(r["year"]) for r in usable)), "records": records,
              "claims": claims, "state": state, "model": settings.GEMINI_MODEL if claims else None}
    if data.project_id:
        snapshot = {**result, "records": [{k: v for k, v in r.items() if k != "excerpt"} for r in records]}
        with workbench.database() as db:
            authorize(db, data.project_id)
            item = workbench.insert_item(db, data.project_id, workbench.ItemInput(
                title=("Research question · " + (data.question or data.keywords))[:160],
                requested_evidence=f"Review {label} search for {data.keywords}. Check synonyms, omitted collections, "
                "study quality and applicability before drawing any conclusion about a possible gap."
            ), workbench.identity())
            snapshot["item_id"] = item["id"]
            workbench.event(db, data.project_id, "literature_search", workbench.identity(), None, snapshot)
            result["item_id"] = item["id"]
    return result


class Appraisal(workbench.InputModel):
    decision: Literal["investigate", "broaden_search", "unsupported"]
    rationale: str = Field(min_length=20, max_length=2000)


@router.post("/{project_id}/{item_id}/appraisals", status_code=201)
def appraise(project_id: str, item_id: str, data: Appraisal, user=Depends(accounts.authenticate)):
    if user["role"] not in {"expert", "research_reviewer"}:
        raise HTTPException(403, "An expert reviewer is required")
    with workbench.database() as db:
        authorize(db, project_id)
        rows = db.execute("SELECT payload FROM events WHERE project_id=?", (project_id,))
        if not any(e["action"] == "literature_search" and e["after"]["item_id"] == item_id
                   for e in (json.loads(row[0]) for row in rows)):
            raise HTTPException(404, "Search unavailable")
        record = {"item_id": item_id, **data.model_dump()}
        workbench.event(db, project_id, "literature_appraisal", user["username"], None, record)
    return record


Group = Annotated[str, Field(min_length=2, max_length=100)]


class Plan(workbench.InputModel):
    sample_only: bool = False
    project_id: str = Field(min_length=1, max_length=64)
    keywords: str = Field(min_length=2, max_length=180, pattern=r"^[\w ,'-]+$")
    settings: list[Group] = Field(min_length=1, max_length=5)
    populations: list[Group] = Field(min_length=1, max_length=5)
    outcome: Group

    @field_validator("settings", "populations", "outcome")
    @classmethod
    def validate_groups(cls, value):
        seen = set()
        for group in [value] if isinstance(value, str) else value:
            terms = group.split("|")
            if len(terms) > 5:
                raise ValueError("Use at most five terms per group.")
            for term in terms:
                key = term.strip().casefold()
                if not re.search(r"\w", key) or key in seen:
                    raise ValueError("Use distinct, nonempty terms.")
                seen.add(key)
        return value


def live_search(terms):
    batches, coverage = {}, []
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = {"PubMed via Europe PMC": pool.submit(pubmed, terms, keep_duplicates=True),
                "Europe PMC": pool.submit(pubmed, terms, True, keep_duplicates=True),
                "ClinicalTrials.gov": pool.submit(trials, terms)}
        for name, job in jobs.items():
            try:
                rows, total, query = job.result()
            except HTTPException as exc:
                coverage.append({"library": name, "error": exc.detail})
                continue
            batches[name] = rows
            coverage.append({"library": name, "total": total, "query": query, "sample": len(rows), "error": ""})
    return batches, coverage


@router.post("/plans", status_code=201)
def plan(data: Plan):
    with workbench.database() as db:
        authorize(db, data.project_id)
    terms = keywords(data.keywords)
    if data.sample_only:
        try:
            batches, coverage = catalogue.Catalogue().screening(terms)
        except (OSError, ValueError, sqlite3.Error, KeyError, RuntimeError):
            raise HTTPException(503, "Local research sample unavailable. No plan saved.") from None
    else:
        batches, coverage = live_search(terms)
    if not batches:
        raise HTTPException(503, "All libraries unavailable. No plan saved.")
    report = planning.build(data, batches, coverage)
    with workbench.database() as db:
        authorize(db, data.project_id)
        item = workbench.insert_item(db, data.project_id, workbench.ItemInput(
            title=("Research plan · " + data.keywords + " · " + data.outcome)[:160],
            requested_evidence="Verify the coverage map and review each proposed research opportunity separately.",
        ), workbench.identity())
        report.update(item_id=item["id"], at=workbench.now(), creator=workbench.identity())
        workbench.event(db, data.project_id, "research_plan", workbench.identity(), None, report)
    return report


class Validation(workbench.InputModel):
    opportunity_id: str = Field(pattern=r"^cell-[0-9]{1,2}$")
    decision: Literal["endorse", "revise", "unsupported"]
    rationale: str = Field(min_length=20, max_length=2000)
    reference: str = Field(default="", max_length=200)


@router.post("/{project_id}/{item_id}/validations", status_code=201)
def validate_opportunity(project_id: str, item_id: str, data: Validation, user=Depends(accounts.authenticate)):
    if user["role"] not in {"expert", "research_reviewer"}:
        raise HTTPException(403, "A research reviewer or expert is required.")
    with workbench.database() as db:
        authorize(db, project_id)
        row = db.execute("""SELECT payload FROM events WHERE project_id=?
                          AND json_extract(payload,'$.action')='research_plan'
                          AND json_extract(payload,'$.after.item_id')=?""", (project_id, item_id)).fetchone()
        if not row:
            raise HTTPException(404, "Plan unavailable.")
        report = json.loads(row[0])["after"]
        if report["creator"] == user["username"]:
            raise HTTPException(403, "Ask a different project reviewer to validate your plan.")
        cell = next((c for c in report["opportunities"] if c["id"] == data.opportunity_id), None)
        if not cell:
            raise HTTPException(404, "Opportunity unavailable.")
        if data.reference and data.reference not in cell["papers"] + cell["trials"]:
            raise HTTPException(422, "Select a record from this opportunity.")
        if data.decision == "endorse" and (report["partial"] or data.reference not in cell["papers"]):
            raise HTTPException(422, "Endorsement requires a complete search run and a matching publication.")
        record = {"item_id": item_id, **data.model_dump()}
        workbench.event(db, project_id, "opportunity_review", user["username"], None, record)
    return record


class AssessmentBatch(workbench.InputModel):
    cell_id: str = Field(pattern=r"^cell-[0-9]{1,2}$")
    labels: dict[str, Literal["include", "exclude", "uncertain"]] = Field(min_length=1, max_length=50)
    rationale: str = Field(min_length=20, max_length=2000)
    previous: int = Field(ge=0)


@router.post("/{project_id}/{item_id}/coverage", status_code=201)
def assess_coverage(project_id: str, item_id: str, data: AssessmentBatch, user=Depends(accounts.authenticate)):
    if user["role"] not in {"expert", "research_reviewer"}:
        raise HTTPException(403, "A research reviewer or expert is required.")
    with workbench.database() as db:
        authorize(db, project_id)
        rows = db.execute("""SELECT sequence,payload FROM events WHERE project_id=?
                          AND json_extract(payload,'$.after.item_id')=? ORDER BY sequence""", (project_id, item_id))
        plan, previous = None, 0
        for row in rows:
            entry = json.loads(row["payload"])
            if entry["action"] == "research_plan":
                plan = entry["after"]
            elif (entry["action"] == "coverage_assessment" and entry["actor"] == user["username"]
                  and entry["after"]["cell_id"] == data.cell_id):
                previous = row["sequence"]
        if not plan or not any(c["id"] == data.cell_id for c in plan["opportunities"]):
            raise HTTPException(404, "Saved map cell unavailable.")
        if plan["creator"] == user["username"]:
            raise HTTPException(403, "Plan authors cannot assess their own map.")
        if set(data.labels) != set(validation.candidates(plan)):
            raise HTTPException(422, "Assess every eligible publication in this search, including unmatched records.")
        if previous != data.previous:
            raise HTTPException(409, "A newer assessment exists. Refresh the project.")
        record = {"item_id": item_id, **data.model_dump()}
        workbench.event(db, project_id, "coverage_assessment", user["username"], None, record)
    return record
