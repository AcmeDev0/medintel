"""Live, opt-in lifecycle test, exclusively for a newly generated disposable researcher."""

import os
import secrets

import httpx


def main():
    headers = {"origin": "https://app.medintel.dev", "apikey": os.environ["LAB_PUBLISHABLE_KEY"]}
    handle = "qa_" + secrets.token_hex(9)
    password = secrets.token_urlsafe(24)
    with httpx.Client(base_url=os.environ["LAB_URL"], headers=headers, timeout=50) as client:

        def post(route, expected=(200,), **body):
            r = client.post(route, json=body)
            if r.status_code not in expected:
                raise RuntimeError((route, r.status_code))
            return r.json() if r.content else None

        service = "/functions/v1/lab-account"
        cohort = "/rest/v1/rpc/mi_adoption"
        post("/functions/v1/lab-register", (201,), handle=handle, password=password)
        email = "r-" + handle + "@lab.medintel.dev"

        def login(value):
            auth = post("/auth/v1/token?grant_type=password", email=email, password=value)
            assert auth["user"]["email"] == email
            client.headers["Authorization"] = "Bearer " + auth["access_token"]

        login(password)
        assert not post(cohort, action="visit")
        assert post(cohort, action="join")
        assert post(cohort, action="question")
        assert not post(cohort, action="withdraw")
        assert not post(cohort, action="status")
        print("Optional participation, milestone and withdrawal passed", flush=True)
        post(service, (403,), action="issue", password=secrets.token_urlsafe(25))
        first = post(service, action="issue", password=password)["code"]
        secret = post(service, action="issue", password=password)["code"]
        post("/auth/v1/logout?scope=local", (204,))
        del client.headers["Authorization"]
        new = secrets.token_urlsafe(25)
        post(service, (403,), action="recover", code=first, password=new)
        assert post(service, action="recover", code=secret, password=new)["handle"] == handle
        post(service, (403,), action="recover", code=secret, password=new)
        login(new)
        print("Code replacement, recovery, replay rejection and fresh login passed", flush=True)
        post(service, action="delete", password=new)
        print("Deleted disposable test account")


if __name__ == "__main__":
    main()
