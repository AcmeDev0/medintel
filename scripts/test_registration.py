"""Opt-in live check. Use only a dedicated test handle stored in the protected test directory."""

import os
import secrets
from pathlib import Path

import httpx


def main():
    headers = {"apikey": os.environ["LAB_PUBLISHABLE_KEY"], "origin": "https://app.medintel.dev"}
    account = Path("data/lab-access/registration.account")
    with httpx.Client(base_url=os.environ["LAB_URL"], headers=headers, timeout=45) as client:
        register = "/functions/v1/lab-register"
        if not account.exists():
            handle = "qa_" + secrets.token_hex(10)
            password = secrets.token_urlsafe(24)
            data = {"handle": handle, "password": password}
            assert (
                client.post(
                    register, json=data, headers={"origin": "https://example.org"}
                ).status_code
                == 403
            )
            assert client.post(register, json={**data, "handle": "bad-"}).status_code == 400
            r = client.post(register, json=data)
            if r.status_code != 201:
                raise RuntimeError(("Registration", r.status_code))
            account.write_text(handle + " " + password)
            assert client.post(register, json=data).status_code in (409, 503)
        handle, password = account.read_text().split()
        login = "/auth/v1/token?grant_type=password"

        def session():
            r = client.post(
                login, json={"email": "r-" + handle + "@lab.medintel.dev", "password": password}
            )
            assert r.status_code == 200
            assert r.json()["user"]["app_metadata"]["mi_lab"] == "researcher"
            return {
                "Authorization": "Bearer " + r.json()["access_token"],
                "Prefer": "return=representation",
            }

        headers = session()
        rest = "/rest/v1/mi_projects"
        r = client.post(rest, json={"name": "QA project"}, headers=headers)
        assert r.status_code == 201
        url = rest + "?id=eq." + r.json()[0]["id"]
        try:
            r = client.post("/auth/v1/logout?scope=local", headers=headers)
            assert r.is_success
            headers = session()
            assert client.get(url, headers=headers).json()[0]["name"] == "QA project"
        finally:
            client.delete(url, headers=headers)
            client.post("/auth/v1/logout?scope=local", headers=headers)
        print("Public researcher session and cross-session project persistence passed")


if __name__ == "__main__":
    main()
