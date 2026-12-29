"""Live smoke test on two controlled workspace accounts. No real files or pilot data."""

from contextlib import closing

from scripts.test_cloud_lab import login, request


def denied(client, method, path, **kwargs):
    response = client.request(method, path, **kwargs)
    if response.status_code not in (400, 401, 403, 409) and not (
        response.status_code == 200 and response.json() == []
    ):
        raise AssertionError((method, response.status_code))


def main():
    rest = "/rest/v1/mi_projects"
    rpc = "/rest/v1/rpc/mi_route_review"
    vault = "/rest/v1/mi_evidence"
    with closing(login("test-a")) as a, closing(login("test-b")) as b:
        pid = request(a, "POST", rest, (201,), json={"name": "Disposable route test"})[0]["id"]
        path = rest + "?id=eq." + pid
        files = vault + "?project=eq." + pid
        try:
            profile = dict(
                product="medicine", site="own", claims="yes", son="pending", radio="no", zone="no"
            )
            state = {
                "factory": {"company": "PRIVATE"},
                "manufacturing": {"profile": profile, "version": "test"},
            }
            request(a, "PATCH", path, json={"state": state})
            payload = dict(project=pid, slot="entity", envelope="example" * 50)
            denied(b, "POST", vault, json=payload)
            request(a, "POST", vault, (201,), json=payload)
            assert request(a, "GET", files)[0]["envelope"] == payload["envelope"]
            denied(b, "GET", files)
            denied(b, "DELETE", files)
            denied(b, "POST", rpc, json=dict(pid=pid, op="invite"))
            code = request(a, "POST", rpc, json=dict(pid=pid, op="invite"))["code"]
            denied(a, "POST", rpc, json=dict(code=code, op="read"))
            snap = request(b, "POST", rpc, json=dict(code=code, op="read"))
            assert snap == {"profile": profile, "version": "test"}
            response = dict(
                code=code, op="submit", decision="revise", note="Synthetic test decision only."
            )
            denied(a, "POST", rpc, json=response)
            assert request(b, "POST", rpc, json=response)["recorded"]
            denied(b, "POST", rpc, json=response)
            status = dict(pid=pid, op="status")
            assert request(a, "POST", rpc, json=status)["current"]
            profile["zone"] = "yes"
            request(a, "PATCH", path, json={"state": state})
            assert not request(a, "POST", rpc, json=status)["current"]
            request(a, "POST", rpc, json=dict(pid=pid, op="revoke"))
            assert request(a, "POST", rpc, json=status) == {}
            assert len(request(a, "GET", files)) == 1
        finally:
            request(a, "DELETE", path, (200, 204))
            for client in [a, b]:
                request(client, "POST", "/auth/v1/logout", (204, 200))
    print(
        "File and review isolation, redaction, one-time response, stale route and revocation passed"
    )


if __name__ == "__main__":
    main()
