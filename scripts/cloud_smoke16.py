"""Run with disposable workspace accounts, never a real researcher's project."""

import base64
import json
import sqlite3
from contextlib import closing

import numpy as np

from scripts.cloud_batch import ROOT
from scripts.test_cloud_lab import login, request


def main():
    rest = "/rest/v1/mi_projects"
    rpc = "/rest/v1/rpc/mi_search"
    with closing(login("test-a")) as a, closing(login("test-b")) as b:
        pid = request(
            a, "POST", rest, (201,), json={"name": "Temporary vector and case smoke test"}
        )[0]["id"]
        single = rest + "?id=eq." + pid
        try:
            state = {
                "regulatoryCase": {
                    "active": "demo",
                    "items": [
                        {
                            "id": "demo",
                            "name": "Synthetic device",
                            "stage": "Preparing",
                            "profile": {"country": "Nigeria"},
                            "done": [],
                            "events": [],
                        }
                    ],
                },
                "signals": [{"topic": "device", "rating": "useful", "paper": "PMC123"}],
            }
            assert (
                request(a, "PATCH", single + "&revision=eq.1", json={"state": state})[0]["state"]
                == state
            )
            assert request(b, "GET", single) == []
            assert request(a, "PATCH", single + "&revision=eq.1", json={"state": {}}) == []
            with closing(
                sqlite3.connect((ROOT / "vectors.sqlite3").as_uri() + "?mode=ro", uri=True)
            ) as db:
                for offset in (0, 3400, 7199):
                    r = json.loads(
                        db.execute(
                            "select record from vectors order by rowid limit 1 offset ?", (offset,)
                        ).fetchone()[0]
                    )
                    v = np.frombuffer(base64.b64decode(r[-1]), dtype=np.int8).astype(float)
                    vector = json.dumps((v / np.linalg.norm(v)).tolist())
                    data = dict(pid=pid, scope=[r[0]], keywords=[r[8].split()[0]], embedding=vector)
                    hits = request(a, "POST", rpc, json=data)
                    assert len(hits) == 1 and hits[0]["paper"] == r[0] and hits[0]["body"] == r[5]
                    assert hits[0]["similarity"] > 0.99
                    request(b, "POST", rpc, (403,), json=data)
                    data.update(scope=[], embedding=None)
                    assert request(a, "POST", rpc, json=data)
                    print("Verified", r[0], "scope, passage, vector and owner boundary", flush=True)
        finally:
            request(a, "DELETE", single)


if __name__ == "__main__":
    main()
