"""Named workbench accounts and project membership controls."""

import csv
import io
import json

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response

from app import accounts, research, workbench
from app.config import settings
from app.security import rate_limit
from app.services.validation import benchmark

router = APIRouter(prefix="/projects", dependencies=[
    Depends(rate_limit("workbench", lambda: settings.RATE_LIMIT_WORKBENCH_PER_MINUTE)),
    Depends(accounts.authenticate),
])


@router.get("/me")
def profile(user=Depends(accounts.authenticate)):
    return user


@router.post("/accounts", status_code=201)
def provision(data: accounts.Account):
    return accounts.administer(data, "create")


@router.post("/accounts/{action}")
def manage(action: str, data: accounts.Username):
    if action not in {"disable", "rotate"}:
        raise HTTPException(404)
    return accounts.administer(data, action)


@router.post("/{project_id}/members")
def share(project_id: str, data: accounts.Membership):
    return run(accounts.membership, project_id, data)


def run(operation, *args):
    try:
        return operation(*args)
    except workbench.MissingRecord as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from None
    except workbench.ReviewConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    except ValueError:
        raise HTTPException(status_code=422, detail="Review data is invalid. Check source, evidence ownership and status requirements.") from None


@router.get("")
def list_projects():
    return {"projects": run(workbench.list_projects)}


@router.post("", status_code=201)
def create_project(data: workbench.ProjectInput):
    return run(workbench.create_project, data)


@router.get("/research/catalogue")
def research_catalogue():
    try:
        return research.catalogue()
    except (OSError, ValueError):
        raise HTTPException(503, "Research collection unavailable or invalid.") from None


@router.post("/{project_id}/items/{item_id}/research", status_code=201)
def link_research(project_id: str, item_id: str, data: research.Link):
    try:
        return run(research.attach, project_id, item_id, data)
    except OSError:
        raise HTTPException(503, "Research collection unavailable.") from None


@router.get("/{project_id}")
def get_project(project_id: str):
    snapshot = run(workbench.project_snapshot, project_id)
    snapshot["benchmarks"] = benchmark(snapshot["events"])
    return snapshot


@router.post("/{project_id}/evidence", status_code=201)
def add_evidence(project_id: str, data: workbench.EvidenceInput):
    return run(workbench.add_evidence, project_id, data)


@router.post("/{project_id}/items", status_code=201)
def add_item(project_id: str, data: workbench.ItemInput):
    return run(workbench.add_item, project_id, data)


@router.post("/{project_id}/items/{item_id}/decisions")
def record_decision(project_id: str, item_id: str, data: workbench.DecisionInput):
    if workbench.identity() != workbench.ADMIN:
        data.reviewer = workbench.identity()
    return run(workbench.record_decision, project_id, item_id, data)


@router.get("/{project_id}/items/{item_id}/source-check")
def verify_mapping(project_id: str, item_id: str):
    return run(workbench.verify_mapping, project_id, item_id)


@router.post("/{project_id}/items/{item_id}/mapping-reviews")
def review_mapping(project_id: str, item_id: str, data: workbench.MappingReviewInput):
    if workbench.identity() != workbench.ADMIN:
        data.reviewer = workbench.identity()
    return run(workbench.review_mapping, project_id, item_id, data)


def csv_cell(value):
    text = str(value or "")
    if text.lstrip().startswith(("=", "+", "-", "@")) or text.startswith(("\t", "\r", "\n")):
        return "'" + text
    return text


@router.get("/{project_id}/export")
def export_project(project_id: str, format: str = Query(default="json", pattern="^(json|csv)$")):
    snapshot = run(workbench.project_snapshot, project_id)
    if format == "json":
        snapshot["benchmarks"] = benchmark(snapshot["events"])
        body = json.dumps({"exported_at": workbench.now(), **snapshot}, ensure_ascii=False, indent=2)
        media_type = "application/json"
    else:
        output = io.StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(["project", "product_version", "item", "requested_evidence", "basis", "status",
                         "evidence_references", "reviewer", "rationale", "source_document", "source_url",
                         "source_locator", "source_excerpt", "mapping_status", "source_currency", "item_version",
                         "source_page", "mapping_reviewer", "applicability_note", "research_background_json"])
        evidence = {record["id"]: record for record in snapshot["evidence"]}
        for item in snapshot["items"]:
            source = item["source"] or {}
            references = "; ".join(f"{evidence[key]['reference']} (v{evidence[key]['version']})"
                                   for key in item["evidence_ids"])
            writer.writerow([csv_cell(value) for value in (
                snapshot["project"]["name"], snapshot["project"]["product_version"], item["title"],
                item["requested_evidence"], item["basis"], item["status"], references,
                item["reviewer"], item["rationale"], source.get("title"), source.get("url"),
                source.get("locator"), source.get("excerpt"), source.get("effective_mapping_status", "not_source_backed"),
                source.get("currency"), item["version"],
                source.get("page"), source.get("mapping_review", {}).get("reviewer"),
                source.get("mapping_review", {}).get("applicability_note"),
                json.dumps(item["research"], ensure_ascii=False),
            )])
        body, media_type = "\ufeff" + output.getvalue(), "text/csv"
    filename = f"medintel-{snapshot['project']['id']}.{format}"
    return Response(body, media_type=media_type, headers={
        "Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "no-store",
    })
