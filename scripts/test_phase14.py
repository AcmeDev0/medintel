"""Disposable production checks. Never list, book or contact a real specialist."""

import hashlib
import os
import secrets
from contextlib import ExitStack

import httpx


def main():
    with ExitStack() as stack:

        def register():
            client = stack.enter_context(
                httpx.Client(
                    base_url=os.environ["LAB_URL"],
                    timeout=45,
                    headers={
                        "apikey": os.environ["LAB_PUBLISHABLE_KEY"],
                        "origin": "https://app.medintel.dev",
                    },
                )
            )
            email = secrets.token_hex(10) + "@example.test"
            handle = "e-" + hashlib.sha256(("medintel-email-v1|" + email).encode()).hexdigest()[:48]
            password = secrets.token_urlsafe(24)
            client.post(
                "/functions/v1/lab-register", json=dict(handle=handle, password=password)
            ).raise_for_status()
            login = client.post(
                "/auth/v1/token?grant_type=password",
                json=dict(email="r-" + handle + "@lab.medintel.dev", password=password),
            )
            client.headers.update(
                {"Authorization": "Bearer " + login.raise_for_status().json()["access_token"]}
            )

            def cleanup():
                client.post(
                    "/functions/v1/lab-account", json=dict(action="delete", password=password)
                ).raise_for_status()

            stack.callback(cleanup)
            return client

        def rpc(client, op, *, denied=False, **args):
            r = client.post("/rest/v1/rpc/mi_business", json=dict(op=op, args=args))
            if denied:
                assert r.status_code in (400, 403, 409), r.status_code
                return None
            return r.raise_for_status().json()

        a, b = register(), register()
        print("Email login, two test accounts")
        rpc(a, "create", name="Synthetic workspace")
        team = rpc(a, "overview")["teams"][0]["id"]
        assert not rpc(b, "overview")["teams"]
        rpc(b, "edit", team=team, board="private", revision=1, denied=True)
        for role in ["viewer", "editor"]:
            code = rpc(a, "invite", team=team, role=role)["code"]
            rpc(b, "join", alias="Testing", code=code)
            rpc(b, "join", alias="Testing", code=code, denied=True)
            rpc(b, "edit", team=team, board="draft", revision=1, denied=role == "viewer")
            seat = rpc(a, "overview")["teams"][0]["members"][0]
            rpc(a, "remove", team=team, id=seat["id"])
            assert not rpc(b, "overview")["teams"]
        rpc(a, "edit", team=team, board="stale", revision=1, denied=True)
        rpc(a, "disband", team=team)
        rpc(
            b,
            "apply",
            name="Synthetic only",
            specialty="Demo",
            credential="Unverified test",
            consent="yes",
        )
        eid = rpc(b, "overview")["application"]["id"]
        assert all(x["id"] != eid for x in rpc(a, "overview")["directory"])
        rpc(b, "withdraw_profile")
        rpc(a, "enrol", sector="test", denied=True)
        rpc(a, "enrol", sector="test", consent="yes")
        rpc(a, "report", minutes=2, rating=4, outcome="assisted")
        assert rpc(a, "overview")["pilot"]["reported"]
        rpc(a, "withdraw")
        assert not rpc(a, "overview")["pilot"]
        status = (
            a.post("/functions/v1/lab-billing", json={"action": "status"}).raise_for_status().json()
        )
        print(
            "Teams, replay prevention, pending directory and pilot withdrawal passed. Paystack test configured:",
            status["configured"],
        )
        assert a.post(
            "/rest/v1/rpc/mi_test_order",
            json={
                "op": "paid",
                "account_id": "00000000-0000-0000-0000-000000000000",
                "reference": "synthetic",
            },
        ).status_code in (401, 403, 404)
    print("Temporary accounts removed")


if __name__ == "__main__":
    main()
