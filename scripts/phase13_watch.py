"""Check the fixed public source list. Never promote policy changes automatically."""

import argparse
import hashlib
import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlparse

import httpx

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "beta/agency-status.json"


def check(item):
    key, (_, url) = item
    host = urlparse(url).hostname
    if not host or not host.endswith(".gov.ng") or not url.startswith("https://"):
        raise ValueError("Only fixed Nigerian government sources are supported")
    record = {"url": url}
    try:
        with httpx.Client(timeout=20) as client:
            for _ in range(4):
                r = client.get(url)
                if r.is_redirect:
                    target = r.next_request.url
                    if target.scheme != "https" or target.host.removeprefix(
                        "www."
                    ) != host.removeprefix("www."):
                        raise ValueError("Verify redirect")
                    url = str(target)
                    continue
                r.raise_for_status()
                if url.lower().endswith(".pdf"):
                    if not r.content.startswith(b"%PDF"):
                        raise ValueError("Expected PDF")
                    data = r.content
                else:
                    text = re.sub(r"(?is)<(script|style|noscript)\b[^>]*>.*?</\1>", " ", r.text)
                    data = " ".join(re.sub("<[^>]*>", " ", text).split()).encode()
                    if len(data) < 300 or any(
                        x in data.lower()
                        for x in [b"just a moment", b"access denied", b"captcha challenge"]
                    ):
                        raise ValueError("Manual check")
                record["sha256"] = hashlib.sha256(data).hexdigest()
                break
    except (ValueError, httpx.HTTPError):
        pass
    return key, record


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--baseline", action="store_true")
    opts = args.parse_args()
    sources = json.loads(
        subprocess.check_output(  # noqa: S603 - fixed repository command
            [  # noqa: S607 - Node from the build environment
                "node",
                "--input-type=module",
                "-e",
                "import {sources} from './beta/routes.mjs';console.log(JSON.stringify(sources))",
            ],
            cwd=ROOT,
        )
    )
    old = json.loads(BASE.read_text(encoding="utf8"))["sources"] if BASE.exists() else {}
    with ThreadPoolExecutor(5) as pool:
        records = dict(pool.map(check, sources.items()))
    changed = []
    for key, row in records.items():
        state = (
            "unavailable"
            if not row.get("sha256")
            else "unchanged"
            if row == old.get(key)
            else "changed"
        )
        print(key, state)
        if state == "unavailable":
            print(f"::warning::Manual verification needed for {key}")
        if row != old.get(key):
            changed.append(key)
    output = {"checked": datetime.now(UTC).date().isoformat(), "sources": records}
    target = BASE if opts.baseline else ROOT / "agency-check.json"
    target.write_text(json.dumps(output, indent=2) + "\n", encoding="utf8")
    if not opts.baseline and (changed or old.keys() != records.keys()):
        raise SystemExit("Source review needed. Check differences and unreachable URLs.")


if __name__ == "__main__":
    main()
