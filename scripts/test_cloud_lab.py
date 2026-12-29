"""Live isolation smoke test with disposable accounts and no real research data."""

import os
import secrets
from contextlib import closing
from pathlib import Path

import httpx

DIR = Path("data/lab-access")
BASE = os.environ.get("LAB_URL")
KEY = os.environ.get("LAB_PUBLISHABLE_KEY")


def request(client, method, path, allowed=(200,), **kwargs):
    result = client.request(method, path, **kwargs)
    if result.status_code not in allowed:
        raise RuntimeError((path.split("?")[0], result.status_code))
    return result.json() if result.content else None


def login(name):
    client = httpx.Client(base_url=BASE, headers={"apikey": KEY}, timeout=60)
    account = DIR / (name + ".account")
    if not account.exists():
        password = secrets.token_urlsafe(28)
        data = {"password": password, "invite": (DIR / (name + ".txt")).read_text().strip()}
        created = request(client, "POST", "/functions/v1/lab-enroll", (201,), json=data)
        account.write_text(created["handle"] + " " + password)
        request(client, "POST", "/functions/v1/lab-enroll", (403,), json=data)
    handle, password = account.read_text().split()
    auth = request(
        client,
        "POST",
        "/auth/v1/token?grant_type=password",
        json={"email": handle + "@lab.medintel.dev", "password": password},
    )
    client.headers.update(
        {"Authorization": "Bearer " + auth["access_token"], "Prefer": "return=representation"}
    )
    return client


def verify_corpus(db, client, rpc, pid):
    import json
    import re

    import numpy as np

    items = dict(db.execute("select id,metadata from papers"))
    terms = json.loads(Path("beta/terms.json").read_text(encoding="utf8"))
    terms_needed = {"phototherapy", "nigeria"}
    ids = [
        key
        for key, raw in items.items()
        if terms_needed.issubset(
            re.findall("[a-z0-9]+", (json.loads(raw)["title"] + " " + terms[key]).lower())
        )
    ]
    assert 0 < len(ids) <= 100
    data = dict(pid=pid, scope=ids, keywords=sorted(terms_needed), embedding=None)
    hits = request(client, "POST", rpc, json=data)
    if not hits or any(h["paper"] not in ids for h in hits):
        raise RuntimeError("Nigerian phototherapy scope mismatch")
    for hit in hits:
        stored = db.execute(
            "select body from passages where paper=? and ordinal=?", (hit["paper"], hit["ordinal"])
        ).fetchone()
        if not stored or hit["body"] != stored[0]:
            raise RuntimeError("Source text mismatch")
    print(len(ids), "catalogue matches,", len(hits), "passages checked against local originals")
    print("Sample", [h["paper"] for h in hits[:4]])
    count = db.execute("select count(*) from passages").fetchone()[0]
    for offset in (count // 4, count // 2, 3 * count // 4, count - 1):
        key, n, vector = db.execute(
            "select paper,ordinal,vector from passages order by id limit 1 offset ?", (offset,)
        ).fetchone()
        data.update(
            scope=[], keywords=[], embedding=str(np.frombuffer(vector, dtype="<f4").tolist())
        )
        rows = request(client, "POST", rpc, json=data)
        if not any(
            h["paper"] == key and h["ordinal"] == n and h["similarity"] > 0.99 for h in rows
        ):
            raise RuntimeError(f"Vector mismatch at offset {offset}")
    print("Vector checks passed across the entire corpus")


def main():
    rest = "/rest/v1/mi_projects"
    with httpx.Client(base_url=BASE, headers={"apikey": KEY}) as guest:
        request(guest, "GET", rest, (401, 403))
    with closing(login("test-a")) as a, closing(login("test-b")) as b:
        project = request(a, "POST", rest, (201,), json={"name": "Disposable isolation check"})[0]
        single = rest + "?id=eq." + project["id"]
        try:
            if request(b, "GET", single) or request(b, "PATCH", single, json={"name": "Denied"}):
                raise RuntimeError("Isolation failed")
            if request(b, "DELETE", single):
                raise RuntimeError("Cross-account deletion was possible")
            data = {"state": {"test": "synthetic"}}
            if request(a, "PATCH", single + "&revision=eq.1", json=data)[0]["revision"] != 2:
                raise RuntimeError("Revision error")
            if request(a, "PATCH", single + "&revision=eq.1", json=data):
                raise RuntimeError("Conflict failed")
            print(
                "Owner checks, anonymous denial, isolation and stale-write checks passed",
                flush=True,
            )
            import sqlite3

            import numpy as np

            db = sqlite3.connect("file:data/africa-library/index.sqlite3?mode=ro", uri=True)
            key, n, vec = db.execute(
                "select paper,ordinal,vector from passages order by id limit 1"
            ).fetchone()
            body = {
                "pid": project["id"],
                "embedding": str(np.frombuffer(vec, dtype="<f4").tolist()),
                "scope": [],
                "keywords": ["research"],
            }
            rpc = "/rest/v1/rpc/mi_search"
            request(b, "POST", rpc, (403,), json=body)
            hits = request(a, "POST", rpc, json=body)
            if not any(
                h["paper"] == key and h["ordinal"] == n and h["similarity"] > 0.99 for h in hits
            ):
                raise RuntimeError("Vector mismatch")
            print("Verified exact passage retrieval and foreign project rejection", flush=True)
            body.update(embedding=None, keywords=["nigeria", "phototherapy"])
            hits = request(a, "POST", rpc, json=body)
            if not hits:
                raise RuntimeError("No seeded vector results")
            print("Hybrid retrieval", len(hits), hits[0]["paper"], hits[0]["hits"], flush=True)
            body.update(scope=[hits[0]["paper"]])
            scoped = request(a, "POST", rpc, json=body)
            if not scoped or any(h["paper"] not in body["scope"] for h in scoped):
                raise RuntimeError("Scope mismatch")
            print("Scoped vector retrieval passed")
            if os.environ.get("LAB_VERIFY_FULL") == "1":
                verify_corpus(db, a, rpc, project["id"])
                with closing(
                    sqlite3.connect("file:data/lab-extension/index.sqlite3?mode=ro", uri=True)
                ) as supplement:
                    for key, n, vec in supplement.execute(
                        "select paper,ordinal,vector from passages order by id desc limit 1"
                    ):
                        data = dict(
                            pid=project["id"],
                            scope=[key],
                            keywords=[],
                            embedding=str(np.frombuffer(vec, dtype="<f4").tolist()),
                        )
                        samples = request(a, "POST", rpc, json=data)
                        if not any(
                            h["paper"] == key and h["ordinal"] == n and h["similarity"] > 0.99
                            for h in samples
                        ):
                            raise RuntimeError("Supplement vector mismatch")
                        print("Supplement passage verified", key)
            state = {"history": [{"question": "Phototherapy in Nigeria", "hits": hits}]}
            request(a, "PATCH", single + "&revision=eq.2", json={"state": state})
            if request(a, "GET", single)[0]["state"] != state:
                raise RuntimeError("Conversation persistence mismatch")
            print("Conversation round trip passed")
        finally:
            request(a, "DELETE", single, (200, 204))
            for client in (a, b):
                request(client, "POST", "/auth/v1/logout", (204, 200))


if __name__ == "__main__":
    main()
