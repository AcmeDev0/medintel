"""Project-scoped proposal drafts and independent, version-specific reviews."""
import json
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field

from app import accounts, workbench
from app.api.discovery import authorize
from app.config import settings
from app.security import rate_limit
from app.services.planning import label

router = APIRouter(prefix="/discovery/{project_id}/{item_id}/proposals/{cell_id}", dependencies=[
    Depends(rate_limit("proposal", lambda: settings.RATE_LIMIT_WORKBENCH_PER_MINUTE)),
    Depends(accounts.authenticate),
])

DESIGNS = {
    "Scoping review": {
        "sampling": "Define eligibility, databases, search dates, duplicate removal and independent screening.",
        "instruments": "Pilot an extraction sheet for setting, population, outcome definition, follow-up and limitations.",
        "analysis": "Map coverage by study design and setting. Separate missing reporting from absent evidence.",
    },
    "Cross-sectional study": {
        "sampling": "Define the sampling frame, recruitment period, precision target, nonresponse and design effect.",
        "instruments": "Specify measures, translation, instrument validation and a pilot procedure.",
        "analysis": "Define the denominator, uncertainty intervals, sampling weights and potential confounders.",
    },
    "Cohort study": {
        "sampling": "Define comparison groups, time zero, outcome frequency assumptions, power and expected attrition.",
        "instruments": "Specify baseline and follow-up measures, assessor training and quality checks.",
        "analysis": "Prespecify the effect measure, follow-up window, confounders and sensitivity to loss to follow-up.",
    },
    "Qualitative study": {
        "sampling": "Justify purposive selection, variation in participants and a stopping criterion.",
        "instruments": "Develop a topic guide, pilot prompts and specify recording and transcription safeguards.",
        "analysis": "Describe coding, reflexivity, discrepant cases and checks on interpretation.",
    },
}


class Sections(workbench.InputModel):
    title: str = Field(min_length=5, max_length=500)
    problem: str = Field(min_length=20, max_length=4000)
    question: str = Field(min_length=5, max_length=1000)
    objectives: str = Field(min_length=10, max_length=3000)
    hypothesis: str = Field(default="", max_length=1500)
    design: Literal["Scoping review", "Cross-sectional study", "Cohort study", "Qualitative study"]
    sampling: str = Field(default="", max_length=3000)
    instruments: str = Field(default="", max_length=3000)
    analysis: str = Field(default="", max_length=3000)
    ethics: str = Field(default="", max_length=3000)
    timeline: str = Field(default="", max_length=2000)
    budget: str = Field(default="", max_length=2000)


class Revision(workbench.InputModel):
    version: int = Field(ge=0)
    endorsement: int = Field(ge=1)
    sections: Sections
    notes: dict[str, str] = Field(min_length=1, max_length=50)
    submit: bool = False


class Review(workbench.InputModel):
    version: int = Field(ge=1)
    decision: Literal["recommend", "revise", "decline"]
    rationale: str = Field(min_length=20, max_length=3000)


def load(db, project_id, item_id, cell_id, user):
    authorize(db, project_id)
    rows = db.execute("""SELECT sequence,payload FROM events WHERE project_id=?
                         AND json_extract(payload,'$.after.item_id')=? ORDER BY sequence""", (project_id, item_id))
    plan, votes, versions, reviews = None, {}, [], []
    for row in rows:
        event = json.loads(row["payload"])
        data = event["after"]
        if event["action"] == "research_plan":
            plan = data
        elif data.get("opportunity_id") == cell_id:
            entry = dict(data, sequence=row["sequence"], actor=event["actor"], at=event["at"])
            if event["action"] == "opportunity_review":
                votes[event["actor"]] = entry
            elif event["action"] == "proposal_revision":
                versions.append(entry)
            elif event["action"] == "proposal_review":
                reviews.append(entry)
    if not plan:
        raise HTTPException(404, "Plan unavailable.")
    cell = next((c for c in plan["opportunities"] if c["id"] == cell_id), None)
    if not cell:
        raise HTTPException(404, "Opportunity unavailable.")
    papers = {r["id"]: r for r in plan["records"] if r["id"] in cell["papers"] and not r["excluded"]}
    valid = bool(votes) and not plan["partial"] and all(
        v["decision"] == "endorse" and v["reference"] in papers for v in votes.values())
    endorsement = max(v["sequence"] for v in votes.values()) if valid else None
    if not valid and not versions:
        raise HTTPException(409, "An independent endorsement is required. Resolve outstanding objections first.")
    latest = versions[-1] if versions else None
    authors = {plan["creator"], *(v["actor"] for v in versions)}
    can_review = bool(latest and latest["submitted"] and endorsement == latest["endorsement"]
                      and user["role"] in {"expert", "research_reviewer"} and user["username"] not in authors)
    group = f"{label(cell['population'])} in {label(cell['setting'])}"
    topic = plan["criteria"]["keywords"]
    outcome = label(plan["criteria"]["outcome"])
    initial = {
        "title": f"{topic} and {outcome} among {group}",
        "problem": (f"The project search identified {len(papers)} publication records mentioning terms for {group}. "
                    f"Of these, {len(cell['aligned'])} also mentioned {outcome}. "
                    "Full-text assessment is needed to establish applicability and remaining uncertainties."),
        "question": cell["question"], "objectives": cell["objective"], "design": "Scoping review",
    }
    return {"endorsement": endorsement, "votes": list(votes.values()), "versions": versions, "reviews": reviews,
            "can_review": can_review, "papers": papers, "designs": DESIGNS,
            "sections": latest["sections"] if latest else Sections(**initial).model_dump(),
            "guidance": [cell["method"], *cell["next_steps"]], "query": plan["criteria"], "searched": plan["at"]}


@router.get("")
def workspace(project_id: str, item_id: str, cell_id: str, user=Depends(accounts.authenticate)):
    with workbench.database() as db:
        return load(db, project_id, item_id, cell_id, user)


@router.post("", status_code=201)
def revise(project_id: str, item_id: str, cell_id: str, data: Revision, user=Depends(accounts.authenticate)):
    with workbench.database() as db:
        state = load(db, project_id, item_id, cell_id, user)
        if data.version != len(state["versions"]) or state["endorsement"] != data.endorsement:
            raise HTTPException(409, "Proposal or gap assessment changed. Reopen the plan before editing.")
        sections = data.sections.model_dump()
        if data.submit:
            for key in ("sampling", "instruments", "analysis", "ethics", "timeline", "budget"):
                if len(sections[key]) < 15:
                    raise HTTPException(422, f"Provide a specific {key} plan before submitting.")
        required = {v["reference"] for v in state["votes"]}
        if not required.issubset(data.notes) or not set(data.notes).issubset(state["papers"]):
            raise HTTPException(422, "Cite all endorsed papers and only publications from this opportunity.")
        references = []
        for ref, note in data.notes.items():
            note = note.strip()
            if len(note) > 1500 or (data.submit and len(note) < 20):
                raise HTTPException(422, "Explain how each cited paper supports the proposal in 20–1500 characters.")
            paper = state["papers"][ref]
            references.append({key: paper.get(key, "") for key in (
                "id", "title", "authors", "year", "doi", "url", "license", "signal", "abstract_hash",
            )} | {"note": note})
        record = {"item_id": item_id, "opportunity_id": cell_id, "version": data.version + 1,
                  "submitted": data.submit, "sections": sections, "references": references,
                  "endorsement": data.endorsement, "validations": state["votes"]}
        workbench.event(db, project_id, "proposal_revision", user["username"], None, record)
    return record


@router.post("/reviews", status_code=201)
def review(project_id: str, item_id: str, cell_id: str, data: Review, user=Depends(accounts.authenticate)):
    with workbench.database() as db:
        state = load(db, project_id, item_id, cell_id, user)
        if data.version != len(state["versions"]):
            raise HTTPException(409, "A newer proposal exists. Reopen the plan.")
        if not state["can_review"]:
            raise HTTPException(403, "Only an independent expert can review a current, endorsed submission.")
        record = {"item_id": item_id, "opportunity_id": cell_id, **data.model_dump()}
        workbench.event(db, project_id, "proposal_review", user["username"], None, record)
    return record
