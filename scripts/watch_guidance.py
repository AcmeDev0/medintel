"""Compare official PDF bytes to pinned editions. Never publish changed material."""
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import httpx

ROOT = Path(__file__).resolve().parents[1]
HOSTS = {"nafdac.gov.ng", "son.gov.ng", "pcn.gov.ng", "ndpc.gov.ng", "sahpra.org.za",
         "fdaghana.gov.gh", "tmda.go.tz"}


def fingerprint(url, client):
    for _ in range(4):
        parsed = urlsplit(url)
        if parsed.scheme != "https" or parsed.netloc.removeprefix("www.") not in HOSTS:
            raise ValueError("Outside authority list")
        with client.stream("GET", url, follow_redirects=False) as response:
            if response.is_redirect:
                url = urljoin(url, response.headers["location"])
                continue
            response.raise_for_status()
            checksum = hashlib.sha256()
            size = 0
            for block in response.iter_bytes(65536):
                if not size and not block.startswith(b"%PDF-"):
                    raise ValueError("Unexpected format")
                size += len(block)
                if size > 32 * 1024**2:
                    raise ValueError("Too large")
                checksum.update(block)
            if not size:
                raise ValueError("Empty")
            return checksum.hexdigest()
    raise ValueError("Redirect limit")


def check(row):
    result = {"source": row["doc_id"], "expected": row["sha256"]}
    try:
        with httpx.Client(timeout=20) as client:
            result["observed"] = fingerprint(row["url"], client)
        result["status"] = ("needs baseline" if not result["expected"] else
                            "unchanged" if result["observed"] == result["expected"] else "changed")
    except (ValueError, KeyError, httpx.HTTPError) as exc:
        result.update(status="unavailable", reason=type(exc).__name__)
    return result


def main():
    def load(name):
        return json.loads((ROOT / "beta" / name).read_text(encoding="utf8"))
    rows = [r for r in load("register.json") if r["jurisdiction"] == "Nigeria" and r["flag"] == "Unverified"]
    with ThreadPoolExecutor(5) as pool:
        report = list(pool.map(check, rows + load("monitor.json")))
    target = ROOT / "data/guidance-watch.json"
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(report, indent=2), encoding="utf8")
    for row in report:
        print(row["source"], row["status"])
    if any(row["status"] == "changed" for row in report):
        raise SystemExit("Edition changed. Suspend affected notes and reassess before updating the baseline.")
    if any(row["status"] != "unchanged" for row in report):
        print("::warning::Some sources require manual verification. Inspect the guidance-watch artifact.")


if __name__ == "__main__":
    main()
