"""Check the public Supabase Google handoff without submitting user credentials."""

import base64
import hashlib
import os
import secrets
from urllib.parse import parse_qs, urlsplit

import httpx


def check_redirect(location, base, client_id):
    target = urlsplit(location)
    params = parse_qs(target.query)
    if target.scheme != "https" or target.netloc != "accounts.google.com":
        raise ValueError("Unexpected Google authorization host")
    expected = {
        "client_id": client_id,
        "redirect_uri": base + "/auth/v1/callback",
        "response_type": "code",
    }
    for key, value in expected.items():
        if params.get(key) != [value]:
            raise ValueError(f"Unexpected {key}")
    if not params.get("state") or "client_secret" in params:
        raise ValueError("Invalid authorization parameters")


def main():
    base = os.environ["LAB_URL"].rstrip("/")
    client_id = os.environ["LAB_GOOGLE_CLIENT_ID"]
    origin = os.environ.get("LAB_ORIGIN", "https://app.medintel.dev")
    challenge = hashlib.sha256(secrets.token_urlsafe(48).encode()).digest()
    with httpx.Client(timeout=30, follow_redirects=False) as session:
        response = session.get(
            base + "/auth/v1/settings", headers={"apikey": os.environ["LAB_PUBLISHABLE_KEY"]}
        )
        response.raise_for_status()
        settings = response.json()
        if not settings["external"].get("google"):
            raise SystemExit("Google provider disabled")
        if settings.get("mailer_autoconfirm") or not settings["external"].get("email"):
            raise SystemExit("Check email provider and confirmation settings")
        handoff = session.get(
            base + "/auth/v1/authorize",
            params={
                "provider": "google",
                "redirect_to": origin.rstrip("/") + "/workspace",
                "code_challenge_method": "s256",
                "code_challenge": base64.urlsafe_b64encode(challenge).decode().rstrip("="),
            },
        )
        if not handoff.is_redirect:
            raise SystemExit(f"Expected a redirect, got HTTP {handoff.status_code}")
        check_redirect(handoff.headers["location"], base, client_id)
    print("Google authorization host, client, state and callback checked. Consent was not tested.")


if __name__ == "__main__":
    main()
