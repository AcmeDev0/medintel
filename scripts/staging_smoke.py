"""Run a disposable production-mode API on loopback and exit after checking it."""

import os
import secrets
import socket
import tempfile
import threading
import time
from pathlib import Path

import httpx
import uvicorn


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def main():
    key = secrets.token_urlsafe(36)
    origin = "https://staging.invalid"
    with tempfile.TemporaryDirectory() as directory, socket.socket() as listener:
        os.environ.update(
            APP_ENV="production", ADMIN_API_KEY=key, DATABASE_URL="", QUEUE_IMPORTS="false",
            ALLOWED_ORIGINS=origin, ALLOW_BUILTIN_DEMO_CORPUS="false", RATE_LIMIT_ENABLED="true",
            GEMINI_API_KEY="", STORAGE_KEY="", SUPABASE_URL="",
            WORKBENCH_DB=str(Path(directory) / "smoke.sqlite3"),
        )
        listener.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config("app.main:app", access_log=False, log_level="warning"))
        worker = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        worker.start()
        try:
            deadline = time.monotonic() + 90
            while not server.started:
                check(worker.is_alive() and time.monotonic() < deadline, "Server startup failed")
                time.sleep(0.1)
            with httpx.Client(base_url=f"http://127.0.0.1:{listener.getsockname()[1]}",
                              trust_env=False, timeout=10) as client:
                for route, status in (("/health", "healthy"), ("/ready", "ready")):
                    response = client.get(route)
                    check(response.status_code == 200 and response.json()["status"] == status, route)
                page = client.get("/")
                check(page.status_code == 200 and page.headers.get("x-frame-options") == "DENY",
                      "Missing UI or framing protection")
                check(client.get("/openapi.json").status_code == 404, "API schema exposed")
                for headers in ({}, {"X-API-Key": "invalid"}):
                    check(client.get("/api/projects", headers=headers).status_code in (401, 403),
                          "Private project endpoint did not reject credentials")
                result = client.get("/api/projects", headers={"X-API-Key": key, "Origin": origin})
                check(result.status_code == 200 and result.json()["projects"] == [],
                      "Expected isolated empty workspace")
                check(result.headers.get("access-control-allow-origin") == origin, "Allowed CORS")
                denied = client.get("/health", headers={"Origin": "https://unknown.invalid"})
                check("access-control-allow-origin" not in denied.headers, "Unexpected CORS")
        finally:
            server.should_exit = True
            worker.join(timeout=10)
        check(not worker.is_alive(), "Server did not shut down")
    print("Passed production startup, health, readiness, UI, access control, CORS and shutdown.")


if __name__ == "__main__":
    main()
