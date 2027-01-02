"""Opt-in live check. Use only a dedicated test handle stored in the protected test directory."""

import os
from pathlib import Path

import httpx


def main():
    headers = {"apikey": os.environ["LAB_PUBLISHABLE_KEY"], "origin": "https://app.medintel.dev"}
    account = Path("data/lab-access/registration.account")
    with httpx.Client(base_url=os.environ["LAB_URL"], headers=headers, timeout=45) as client:
        register = "/functions/v1/lab-register"
        assert client.post(register, json={}).status_code == 410
        if not account.exists():
            print("Retired public signup confirmed. No legacy QA account provisioned.")
            return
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
