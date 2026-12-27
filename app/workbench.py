"""Persistent, single-workspace evidence reviews. No provider calls or file uploads.

Study this after corpus.py and source_verification.py. Pydantic models define
accepted inputs; SQLite transactions preserve a decision together with its audit
event. Expected-version checks prevent one reviewer silently overwriting another.
Evidence references describe external artefacts; they do not fetch their content.
"""

import json
import sqlite3
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.config import settings
from app.corpus import inspect_entry, registry
from app.source_verification import check_source

ADMIN = "legacy-admin"
principal = ContextVar("principal", default=None)


def identity():
    user = principal.get()
    if not user:
        raise PermissionError("An authenticated principal is required")
    return user


def assurance():
    return "personal_access_key" if identity() != ADMIN else "self_reported_admin_workspace"


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ProjectInput(InputModel):
    name: str = Field(min_length=3, max_length=120)
    intended_use: str = Field(min_length=10, max_length=3000)
    jurisdiction: str = Field(default="Nigeria", min_length=2, max_length=120)
    clinical_role: str = Field(min_length=3, max_length=500)
    users: str = Field(min_length=3, max_length=500)
    population: str = Field(min_length=3, max_length=500)
    owner: str = Field(min_length=2, max_length=120)
    product_version: str = Field(min_length=1, max_length=100)
    include_planning_prompts: bool = True


class EvidenceInput(InputModel):
    title: str = Field(min_length=3, max_length=160)
    reference: str = Field(min_length=3, max_length=1000)
    version: str = Field(min_length=1, max_length=100)
    owner: str = Field(min_length=2, max_length=120)
    purpose: str = Field(min_length=5, max_length=2000)
    sha256: str = Field(default="", pattern=r"^$|^[a-f0-9]{64}$")


class SourceInput(InputModel):
    doc_id: str = Field(min_length=1, max_length=150)
    locator: str = Field(min_length=1, max_length=200)
    excerpt: str = Field(min_length=5, max_length=500)
    page: int | None = Field(default=None, ge=1, le=10000)

    @field_validator("excerpt")
    @classmethod
    def short_excerpt(cls, value):
        if len(value.split()) > 25:
            raise ValueError("Source excerpts must contain at most 25 words")
        return value


class ItemInput(InputModel):
    title: str = Field(min_length=3, max_length=160)
    requested_evidence: str = Field(min_length=5, max_length=2000)
    source: SourceInput | None = None


class DecisionInput(InputModel):
    expected_version: int = Field(ge=1)
    status: Literal["missing", "evidence_supplied", "under_review", "reviewer_accepted", "not_applicable"]
    evidence_ids: list[str] = Field(default_factory=list, max_length=100)
    reviewer: str = Field(min_length=2, max_length=120)
    rationale: str = Field(min_length=10, max_length=2000)


class MappingReviewInput(InputModel):
    expected_version: int = Field(ge=1)
    decision: Literal["accepted", "rejected"]
    reviewer: str = Field(min_length=2, max_length=120)
    rationale: str = Field(min_length=10, max_length=2000)
    applicability_note: str = Field(min_length=20, max_length=2000)


PLANNING_PROMPTS = (
    ("Intended use and limitations", "Provide a versioned description of the clinical role, users, population and limitations."),
    ("Data provenance and governance", "Reference a non-patient summary of data provenance, permissions and governance decisions."),
    ("Performance evaluation", "Reference a validation plan and results, including limitations and relevant subgroup analyses."),
    ("Risk and human oversight", "Reference the risk register, foreseeable use errors and human oversight decisions."),
    ("Software verification", "Reference the software version, verification results and unresolved defects."),
    ("Monitoring and change planning", "Reference a plan for monitoring performance, handling incidents and reviewing model changes."),
)


class MissingRecord(Exception):
    pass


class ReviewConflict(Exception):
    pass


def now():
    return datetime.now(UTC).isoformat()


@contextmanager
def database():
    """Versioned schema and transactions; serialize writers, including first initialization."""
    if settings.DATABASE_URL:
        from app.postgres import database as cloud_database
        with cloud_database() as db:
            yield db
        return
    path = Path(settings.WORKBENCH_DB)
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("BEGIN IMMEDIATE")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:
            for statement in (
                "CREATE TABLE projects (id TEXT PRIMARY KEY, payload TEXT NOT NULL, created_at TEXT NOT NULL)",
                "CREATE TABLE evidence (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id), payload TEXT NOT NULL)",
                "CREATE TABLE items (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id), payload TEXT NOT NULL, version INTEGER NOT NULL)",
                "CREATE TABLE events (sequence INTEGER PRIMARY KEY AUTOINCREMENT, project_id TEXT NOT NULL REFERENCES projects(id), payload TEXT NOT NULL)",
                "CREATE INDEX evidence_project ON evidence(project_id)",
                "CREATE INDEX items_project ON items(project_id)",
                "CREATE INDEX events_project ON events(project_id)",
            ):
                db.execute(statement)
        if version in (0, 1):
            db.execute("CREATE TABLE accounts (username TEXT PRIMARY KEY, digest TEXT UNIQUE, role TEXT NOT NULL)")
            db.execute("CREATE TABLE members (project_id TEXT REFERENCES projects(id), username TEXT NOT NULL, access TEXT NOT NULL, PRIMARY KEY(project_id, username))")
            db.execute("INSERT INTO members SELECT id, ?, 'owner' FROM projects", (ADMIN,))
            db.execute("CREATE TABLE source_reviews (seq INTEGER PRIMARY KEY, doc_id TEXT NOT NULL, fingerprint TEXT NOT NULL, payload TEXT NOT NULL)")
            db.execute("CREATE INDEX review_document ON source_reviews(doc_id, seq)")
        if version in (0, 1, 2):
            db.execute("""CREATE TABLE IF NOT EXISTS pilot_reviews (
                project_id TEXT NOT NULL REFERENCES projects(id), packet TEXT NOT NULL,
                case_id TEXT NOT NULL, actor TEXT NOT NULL, position_no INTEGER NOT NULL,
                payload TEXT NOT NULL, PRIMARY KEY(project_id,packet,case_id,actor))""")
            db.execute("PRAGMA user_version = 3")
        elif version != 3:
            raise RuntimeError("Unsupported workbench schema version")
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def require_project(db, project_id):
    row = db.execute("SELECT p.payload FROM projects p JOIN members m ON p.id=m.project_id WHERE p.id=? AND m.username=?", (project_id, identity())).fetchone()
    if row is None:
        raise MissingRecord("Project not found")
    return json.loads(row["payload"])


def event(db, project_id, action, actor, before, after):
    payload = {"action": action, "actor": identity() if identity() != ADMIN else actor, "actor_assurance": assurance(),
               "at": now(), "before": before, "after": after}
    db.execute("INSERT INTO events (project_id, payload) VALUES (?, ?)",
               (project_id, json.dumps(payload)))


def source_snapshot(source: SourceInput | None):
    if source is None:
        return None
    records, manifest_hash = registry()
    entries = {entry.doc_id: entry for entry in records}
    if source.doc_id not in entries:
        raise ValueError("Source is not in the corpus registry")
    entry = entries[source.doc_id]
    return {
        **source.model_dump(), "title": entry.title, "url": str(entry.url),
        "document_status": entry.status, "document_review_status": entry.review_status,
        "jurisdiction": entry.jurisdiction, "sha256": entry.sha256,
        "manifest_hash": manifest_hash,
        "mapping_status": "unverified_mapping",
    }


def insert_item(db, project_id, item: ItemInput, actor):
    payload = {"id": str(uuid4()), **item.model_dump(exclude={"source"}),
               "source": source_snapshot(item.source), "status": "missing", "evidence_ids": [],
               "reviewer": "", "rationale": "", "version": 1, "created_at": now(),
               "basis": "source_mapping_proposal" if item.source else "planning_prompt"}
    db.execute("INSERT INTO items VALUES (?, ?, ?, ?)",
               (payload["id"], project_id, json.dumps(payload), 1))
    event(db, project_id, "item_created", actor, None, payload)
    return payload


def create_project(data: ProjectInput):
    payload = {"id": str(uuid4()), **data.model_dump(exclude={"include_planning_prompts"}),
               "created_at": now()}
    with database() as db:
        db.execute("INSERT INTO projects VALUES (?, ?, ?)",
                   (payload["id"], json.dumps(payload), payload["created_at"]))
        db.execute("INSERT INTO members VALUES (?, ?, 'owner')", (payload["id"], identity()))
        event(db, payload["id"], "project_created", data.owner, None, payload)
        if data.include_planning_prompts:
            for title, requested in PLANNING_PROMPTS:
                insert_item(db, payload["id"], ItemInput(title=title, requested_evidence=requested), data.owner)
    return payload


def list_projects():
    with database() as db:
        return [json.loads(row["payload"]) for row in db.execute(
            "SELECT p.payload FROM projects p JOIN members m ON p.id=m.project_id WHERE m.username=? ORDER BY p.created_at DESC, p.id", (identity(),))]


def project_snapshot(project_id):
    with database() as db:
        project = require_project(db, project_id)
        members = [dict(row) for row in db.execute("SELECT username, access FROM members WHERE project_id=?", (project_id,))]
        evidence = [json.loads(row["payload"]) for row in db.execute(
            "SELECT payload FROM evidence WHERE project_id = ? ORDER BY rowid", (project_id,))]
        items = [json.loads(row["payload"]) for row in db.execute(
            "SELECT payload FROM items WHERE project_id = ? ORDER BY rowid", (project_id,))]
        events = [{"sequence": row["sequence"], **json.loads(row["payload"])} for row in db.execute(
            "SELECT sequence, payload FROM events WHERE project_id = ? ORDER BY sequence", (project_id,))]
    try:
        records, manifest_hash = registry()
        sources = {entry.doc_id: inspect_entry(entry, Path(settings.CORPUS_ROOT))
                   for entry in records}
    except (OSError, ValueError):
        manifest_hash, sources = None, {}
    background = {}
    for entry in events:
        if entry["action"] == "research_linked":
            study = entry["after"]
            background.setdefault(study["item_id"], []).append(study)
    for item in items:
        item["research"] = background.get(item["id"], [])
        source = item["source"]
        if source:
            current = sources.get(source["doc_id"])
            source["currency"] = (
                "unavailable" if current is None else
                "changed_since_linked" if source["manifest_hash"] != manifest_hash else
                "requires_review" if not current["eligible_for_indexing"] else "document_reviewed_mapping_unverified"
            )
            accepted = source.get("mapping_status") == "reviewer_accepted_mapping"
            source["effective_mapping_status"] = (
                "reviewer_accepted_mapping" if accepted and current
                and current["eligible_for_indexing"] and source["manifest_hash"] == manifest_hash
                else "needs_re_review" if accepted else source.get("mapping_status", "unverified_mapping")
            )
            if source["effective_mapping_status"] == "reviewer_accepted_mapping":
                source["currency"] = "review_current"
    counts = {status: sum(item["status"] == status for item in items) for status in (
        "missing", "evidence_supplied", "under_review", "reviewer_accepted", "not_applicable")}
    return {"schema_version": 2, "members": members, "project": project, "items": items, "evidence": evidence,
            "events": events, "summary": {"total": len(items), **counts},
            "current_manifest_hash": manifest_hash,
            "notice": "Planning and evidence-review record only. Check each mapping's review status; no compliance determination."}


def add_evidence(project_id, data: EvidenceInput):
    payload = {"id": str(uuid4()), **data.model_dump(), "created_at": now()}
    with database() as db:
        require_project(db, project_id)
        db.execute("INSERT INTO evidence VALUES (?, ?, ?)",
                   (payload["id"], project_id, json.dumps(payload)))
        event(db, project_id, "evidence_added", data.owner, None, payload)
    return payload


def add_item(project_id, data: ItemInput):
    with database() as db:
        require_project(db, project_id)
        return insert_item(db, project_id, data, "Workspace administrator (name not recorded)")


def get_item(db, project_id, item_id):
    require_project(db, project_id)
    row = db.execute("SELECT payload, version FROM items WHERE id = ? AND project_id = ?",
                     (item_id, project_id)).fetchone()
    if row is None:
        raise MissingRecord("Review item not found")
    return row


def verify_mapping(project_id, item_id):
    with database() as db:
        row = get_item(db, project_id, item_id)
        item = json.loads(row["payload"])
    return {"item_version": row["version"], **check_source(item["source"])}


def review_mapping(project_id, item_id, data: MappingReviewInput):
    with database() as db:
        row = get_item(db, project_id, item_id)
        if row["version"] != data.expected_version:
            raise ReviewConflict("This item changed. Reload it before recording your source review.")
        before = json.loads(row["payload"])
        if not before["source"]:
            raise ValueError("A source mapping is required")
        verification = check_source(before["source"])
        if data.decision == "accepted" and not verification["approval_allowed"]:
            raise ReviewConflict(f"Source review cannot be accepted: {verification['reason']}.")
        review = {**data.model_dump(exclude={"expected_version"}), "at": now(),
                  "verification": verification, "actor_assurance": assurance()}
        source = {**before["source"], "mapping_status": (
            "reviewer_accepted_mapping" if data.decision == "accepted" else "reviewer_rejected_mapping"
        ), "mapping_review": review}
        after = {**before, "source": source, "version": row["version"] + 1, "updated_at": now()}
        db.execute("UPDATE items SET payload = ?, version = ? WHERE id = ? AND project_id = ?",
                   (json.dumps(after), after["version"], item_id, project_id))
        event(db, project_id, "mapping_review_recorded", data.reviewer, before, after)
    return after


def record_decision(project_id, item_id, data: DecisionInput):
    with database() as db:
        require_project(db, project_id)
        row = db.execute("SELECT payload, version FROM items WHERE id = ? AND project_id = ?",
                         (item_id, project_id)).fetchone()
        if row is None:
            raise MissingRecord("Review item not found")
        if row["version"] != data.expected_version:
            raise ReviewConflict("This item changed. Reload it before recording your decision.")
        ids = list(dict.fromkeys(data.evidence_ids))
        for evidence_id in ids:
            if db.execute("SELECT 1 FROM evidence WHERE id = ? AND project_id = ?",
                          (evidence_id, project_id)).fetchone() is None:
                raise ValueError("All evidence must belong to this project")
        if data.status in {"evidence_supplied", "under_review", "reviewer_accepted"} and not ids:
            raise ValueError("This status requires at least one evidence reference")
        if data.status == "missing" and ids:
            raise ValueError("Use evidence supplied when linking evidence")
        before = json.loads(row["payload"])
        after = {**before, **data.model_dump(exclude={"expected_version", "evidence_ids"}),
                 "evidence_ids": ids, "version": row["version"] + 1, "updated_at": now()}
        db.execute("UPDATE items SET payload = ?, version = ? WHERE id = ? AND project_id = ?",
                   (json.dumps(after), after["version"], item_id, project_id))
        event(db, project_id, "decision_recorded", data.reviewer, before, after)
    return after
