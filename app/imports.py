"""Private, short-lived upload staging and durable import jobs."""
import hashlib
import json
from uuid import uuid4

import httpx
from fastapi import HTTPException

from app import workbench
from app.config import settings
from app.postgres import database


def storage(method, job, content=None):
    key = settings.STORAGE_KEY
    headers = {"apikey": key, "Content-Type": "application/octet-stream"}
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = "Bearer " + key
    url = settings.SUPABASE_URL.rstrip("/") + "/storage/v1/object/" + settings.STORAGE_BUCKET + "/" + job
    with httpx.stream(method, url, content=content, headers=headers, timeout=45) as response:
        if method == "DELETE" and response.status_code == 404:
            return
        response.raise_for_status()
        if method == "GET":
            raw = bytearray()
            for block in response.iter_bytes():
                raw.extend(block)
                if len(raw) > settings.MAX_UPLOAD_FILE_BYTES:
                    raise ValueError("Oversized staged file")
            return bytes(raw)


def enqueue(project_id, payload, raw=None):
    job = uuid4().hex
    payload["upload"] = raw is not None
    if raw is not None:
        payload["digest"] = hashlib.sha256(raw).hexdigest()
        try:
            storage("POST", job, raw)
        except httpx.HTTPError:
            raise HTTPException(503, "Private upload staging unavailable.") from None
    try:
        with database() as db:
            db.execute("""INSERT INTO imports(id,project_id,owner_name,payload,status)
                          VALUES(?,?,?,?,'queued')""", (job, project_id, workbench.identity(), json.dumps(payload)))
    except Exception:
        if raw is not None:
            storage("DELETE", job)
        raise
    return {"job": job}


def job_status(project_id, job):
    with database(independent=True) as db:
        row = db.execute("SELECT status,result FROM imports WHERE id=? AND project_id=?", (job, project_id)).fetchone()
    if not row:
        raise HTTPException(404, "Import unavailable.")
    return {"status": row[0], "result": json.loads(row[1]) if row[1] else None}
