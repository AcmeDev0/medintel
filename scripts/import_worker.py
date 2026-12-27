"""Run with python -m scripts.import_worker on the private worker service."""
import hashlib
import json
import logging
import time

from app import imports, workbench
from app.api.fulltext import library
from app.config import settings
from app.postgres import database
from app.services import catalogue, pmc


def process():
    with database(independent=True) as db:
        job = db.execute("""UPDATE imports SET status='processing', attempts=attempts+1,
            lease=now()+interval '30 minutes' WHERE id=(SELECT id FROM imports
            WHERE status='queued' OR (status='processing' AND lease<now())
            ORDER BY created_at FOR UPDATE SKIP LOCKED LIMIT 1) RETURNING *""").fetchone()
    if not job:
        return False
    payload = json.loads(job["payload"])
    token = workbench.principal.set(job["owner_name"])
    status, result = "failed", None
    try:
        if job["attempts"] > 3:
            raise RuntimeError("Import lease expired repeatedly")
        index = library(job["project_id"], True)
        if payload["upload"]:
            raw = imports.storage("GET", job["id"])
            if hashlib.sha256(raw).hexdigest() != payload["digest"]:
                raise ValueError("Staged file changed")
            result = index.ingest(payload["paper_id"], raw, payload["suffix"], payload["metadata"], payload["previous"])
        else:
            paper_id = payload["pmcid"]
            raw = catalogue.source(paper_id) if payload.get("from_sample") else pmc.fetch(paper_id)
            meta, sections = pmc.parse(raw, paper_id)
            meta.update(owner=job["owner_name"], allow_ai=payload["allow_ai"])
            result = index.ingest(paper_id, raw, ".xml", meta, sections=sections)
        status = "complete"
    except Exception as exc:
        logging.error("Import failed (%s)", type(exc).__name__)
    finally:
        workbench.principal.reset(token)
    if payload["upload"]:
        imports.storage("DELETE", job["id"])
    with database(independent=True) as db:
        db.execute("""UPDATE imports SET status=?,result=?,payload='{}' WHERE id=? AND attempts=?""",
                   (status, json.dumps(result), job["id"], job["attempts"]))
    return True


if __name__ == "__main__":
    settings.check_runtime()
    if not settings.QUEUE_IMPORTS or not settings.DATABASE_URL:
        raise SystemExit("Configure queued imports and PostgreSQL first.")
    while True:
        try:
            if not process():
                time.sleep(4)
        except Exception as exc:
            logging.error("Worker unavailable (%s)", type(exc).__name__)
            time.sleep(15)
