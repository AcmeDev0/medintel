"""Local discovery only. No ingestion into the regulatory index or external calls."""
import hashlib
import json
from pathlib import Path
from typing import Literal

from pydantic import Field, HttpUrl, model_validator

from app import workbench
from app.config import settings
from app.workbench import InputModel


class Study(InputModel):
    id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,80}$")
    title: str = Field(min_length=3, max_length=300)
    institution: str = Field(min_length=2, max_length=160)
    year: int = Field(ge=1800, le=2100)
    topic: str = Field(min_length=2, max_length=100)
    site: str = Field(min_length=2, max_length=100)
    method: str = Field(min_length=2, max_length=100)
    url: HttpUrl
    abstract: str = Field(default="", max_length=5000)


class Collection(InputModel):
    name: str = Field(min_length=3, max_length=160)
    permission_reference: str = Field(min_length=3, max_length=300)
    permitted_use: Literal["local_display_and_metadata_export"]
    synthetic: bool
    records: list[Study] = Field(max_length=500)

    @model_validator(mode="after")
    def unique_records(self):
        if len({s.id for s in self.records}) != len(self.records) or len(
            {s.url for s in self.records}
        ) != len(self.records):
            raise ValueError("Duplicate study ID or URL")
        return self


class Link(InputModel):
    study_id: str = Field(min_length=1, max_length=80)
    revision: str = Field(pattern=r"^[a-f0-9]{64}$")
    recorder: str = Field(min_length=2, max_length=120)
    rationale: str = Field(min_length=10, max_length=1000)


def catalogue():
    path = Path(settings.RESEARCH_COLLECTION)
    if path.stat().st_size > 5_000_000:
        raise ValueError("Collection too large")
    raw = path.read_bytes()
    data = Collection.model_validate_json(raw).model_dump(mode="json")
    data.pop("permission_reference")
    data["revision"] = hashlib.sha256(raw).hexdigest()
    for study in data["records"]:
        study["access"] = "abstract only" if study["abstract"] else "metadata only"
    return data


def attach(project_id, item_id, link: Link):
    with workbench.database() as db:
        workbench.get_item(db, project_id, item_id)
        data = catalogue()
        if data["revision"] != link.revision:
            raise workbench.ReviewConflict("Collection changed. Reload the study list.")
        study = next((s for s in data["records"] if s["id"] == link.study_id), None)
        if study is None:
            raise workbench.MissingRecord("Study unavailable")
        for row in db.execute("SELECT payload FROM events WHERE project_id = ?", (project_id,)):
            entry = json.loads(row[0])
            if entry["action"] == "research_linked":
                old = entry["after"]
                if (old["item_id"], old["id"], old["revision"]) == (item_id, study["id"], link.revision):
                    raise workbench.ReviewConflict("Study already linked to this item.")
        study.pop("abstract")
        snapshot = {**study, "collection": data["name"], "synthetic": data["synthetic"],
                    "revision": link.revision, "item_id": item_id, "rationale": link.rationale,
                    "role": "unappraised research background"}
        workbench.event(db, project_id, "research_linked", link.recorder, None, snapshot)
        return snapshot
