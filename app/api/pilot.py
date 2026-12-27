"""Authenticated, project-scoped independent reviews and adjudication."""
import json
import sqlite3
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import Field

from app import accounts
from app import workbench as wb
from app.api.discovery import authorize
from app.config import settings
from app.security import rate_limit
from app.services import pilot

router = APIRouter(prefix="/pilot", dependencies=[
    Depends(rate_limit("pilot", lambda: settings.RATE_LIMIT_WORKBENCH_PER_MINUTE)),
    Depends(accounts.authenticate),
])
REVIEWERS = {"expert", "research_reviewer"}


class Criteria(wb.InputModel):
    packet: str = Field(pattern=r"^[a-f0-9]{64}$")
    population: str = Field(min_length=5, max_length=500)
    intervention: str = Field(min_length=5, max_length=500)
    location: str = Field(min_length=5, max_length=500)
    outcomes: str = Field(min_length=5, max_length=500)


class Rating(wb.InputModel):
    packet: str = Field(pattern=r"^[a-f0-9]{64}$")
    case_id: str = Field(pattern=r"^[a-f0-9]{24}$")
    label: str = Field(min_length=2, max_length=30)
    scope: Literal["", "evaluated", "availability", "incidental", "uncertain"] = ""
    rationale: str = Field(min_length=20, max_length=1500)
    chunk: int = Field(ge=1, le=3000)
    quote: str = Field(min_length=10, max_length=300)
    adjudicate: bool = False


def load(project_id, expected=None):
    with wb.database() as db:
        authorize(db, project_id)
    try:
        result = pilot.load()
    except (OSError, ValueError, KeyError, TypeError):
        raise HTTPException(503, "Build and verify the local pilot packet first.") from None
    if expected and result[0] != expected:
        raise HTTPException(409, "Packet changed. Reload before reviewing.")
    return result


def excerpt(case, rows, start):
    try:
        return pilot.evidence(case, rows[case["ref"][0]], start)
    except (OSError, sqlite3.Error, ValueError, KeyError, IndexError):
        raise HTTPException(409, "Source version unavailable. Verify the local packet.") from None


def registered(reviews):
    return any(r["actor"] == wb.identity() for r in reviews.get("criteria", []))


@router.get("/{project_id}")
def board(project_id: str, track: str = "site", domain: str = "", case_id: str = "",
          start: int = Query(1, ge=1, le=3000), user=Depends(accounts.authenticate)):
    if track not in pilot.LABELS:
        raise HTTPException(422, "Unknown review track")
    packet, rows, data, pool = load(project_id)
    with wb.database() as db:
        authorize(db, project_id)
        reviews = pilot.votes(db, project_id, packet)
    reviewer = user["role"] in REVIEWERS
    ready = registered(reviews)
    result = {"packet": packet, "reviewer": reviewer, "registered": ready, "queue": [],
              "summary": pilot.metrics(pool, reviews, data), "labels": pilot.LABELS[track]}
    if reviewer and not ready:
        return result
    for key, case in pool.items():
        if case["track"] != track or (domain and case["domain"] != domain):
            continue
        entries = reviews.get(key, [])
        status, _ = pilot.state(entries)
        done = any(v["actor"] == wb.identity() for v in entries)
        result["queue"].append({"id": key, "domain": case["domain"], "status": status,
                                "mine": done, "first_case": case["first_case"]})
    if case_id:
        if not any(r["id"] == case_id for r in result["queue"]):
            raise HTTPException(404, "Unknown case")
        case = pool[case_id]
        entries = reviews.get(case_id, [])
        status, label = pilot.state(entries)
        can_rate = reviewer and status in ("pending", "disputed") and not any(
            r["actor"] == wb.identity() for r in entries)
        detail = {**excerpt(case, rows, start), "prompt": case["prompt"], "label": label,
                  "can_rate": can_rate, "adjudicate": status == "disputed",
                  "scope_required": track == "site" and case["first_case"]}
        if (status == "disputed" and can_rate) or status in ("agreed", "adjudicated", "unresolved"):
            detail["decisions"] = [{k: v for k, v in r.items() if k != "actor"} for r in entries]
        result["detail"] = detail
    return result


def record(db, project, packet, key, position, payload):
    db.execute("""INSERT INTO pilot_reviews(project_id,packet,case_id,actor,position_no,payload)
               VALUES (?,?,?,?,?,?)""", (project, packet, key, wb.identity(), position,
                                         json.dumps({**payload, "at": wb.now()})))


@router.post("/{project_id}/criteria", status_code=201)
def criteria(project_id: str, data: Criteria, user=Depends(accounts.authenticate)):
    if user["role"] not in REVIEWERS:
        raise HTTPException(403, "Reviewer membership required")
    load(project_id, data.packet)
    with wb.database() as db:
        authorize(db, project_id)
        if registered(pilot.votes(db, project_id, data.packet)):
            raise HTTPException(409, "Criteria already locked")
        record(db, project_id, data.packet, "criteria", 0, data.model_dump(exclude={"packet"}))
    return {"registered": True}


@router.post("/{project_id}/ratings", status_code=201)
def rate(project_id: str, data: Rating, user=Depends(accounts.authenticate)):
    if user["role"] not in REVIEWERS:
        raise HTTPException(403, "Reviewer membership required")
    packet, rows, _, pool = load(project_id, data.packet)
    case = pool.get(data.case_id)
    if not case:
        raise HTTPException(404, "Unknown case")
    required = case["track"] == "site" and case["first_case"]
    if data.label not in pilot.LABELS[case["track"]] or bool(data.scope) != required:
        raise HTTPException(422, "Choose an applicable rating and scope")
    passage = excerpt(case, rows, data.chunk)["passages"][0]
    if data.chunk != passage["chunk"] or data.quote not in passage["text"]:
        raise HTTPException(422, "Use an exact excerpt from the indicated passage")
    with wb.database() as db:
        authorize(db, project_id)
        reviews = pilot.votes(db, project_id, packet)
        if not registered(reviews):
            raise HTTPException(403, "Lock criteria before submitting")
        entries = reviews.get(data.case_id, [])
        expected = "disputed" if data.adjudicate else "pending"
        if pilot.state(entries)[0] != expected or any(r["actor"] == wb.identity() for r in entries):
            raise HTTPException(409, "Already rated or state changed. Refresh the queue.")
        record(db, project_id, packet, data.case_id, len(entries) + 1,
               data.model_dump(exclude={"packet", "case_id"}))
    return {"saved": True}
