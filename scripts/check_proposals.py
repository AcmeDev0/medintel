"""Validate public metadata proposals offline. Never fetch a contributor-provided URL."""

import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1] / "contributions"
REGULATORS = {
    "Nigeria": {
        "nafdac.gov.ng",
        "pcn.gov.ng",
        "son.gov.ng",
        "nesrea.gov.ng",
        "ncc.gov.ng",
        "ndpc.gov.ng",
        "cac.gov.ng",
    },
    "Ghana": {"fdaghana.gov.gh"},
    "Kenya": {"ppb.go.ke"},
    "South Africa": {"sahpra.org.za"},
    "Tanzania": {"tmda.go.tz"},
}
KEYS = {"kind", "market", "title", "url", "edition", "rights", "checked", "status"}


def unique(items):
    fields = dict(items)
    if len(fields) != len(items):
        raise ValueError("Duplicate field")
    return fields


def validate(row):
    if not isinstance(row, dict) or set(row) != KEYS or row["status"] != "pending":
        raise ValueError("Use the exact schema and pending status")
    if any(
        not isinstance(v, str)
        or not v.strip()
        or v != v.strip()
        or len(v) > 350
        or not v.isprintable()
        or any(x in v for x in ("@", "<", ">", "\\", "?", "#"))
        for v in row.values()
    ):
        raise ValueError("Invalid metadata")
    if date.fromisoformat(row["checked"]) > date.today():
        raise ValueError("Future check date")
    url = urlsplit(row["url"])
    if (
        url.scheme != "https"
        or not url.path.startswith("/")
        or url.netloc != url.hostname
        or "%" in url.netloc
    ):
        raise ValueError("Canonical HTTPS URL required")
    if row["kind"] == "research":
        if (
            row["market"] != "Global"
            or not re.fullmatch(r"https://europepmc.org/articles/PMC[1-9]\d{0,11}", row["url"])
            or row["rights"] not in {"CC BY", "CC0", "metadata only"}
        ):
            raise ValueError("Check PMCID, market and rights")
    elif row["kind"] == "regulatory":
        if (
            url.hostname.removeprefix("www.") not in REGULATORS.get(row["market"], set())
            or row["rights"] != "link only"
        ):
            raise ValueError("Check agency host, market and rights")
    else:
        raise ValueError("Unknown kind")
    return row["url"]


def check(folder):
    seen = set()
    for file in sorted(folder.iterdir()):
        if file.name == "README.md":
            continue
        if (
            file.is_symlink()
            or not file.is_file()
            or not re.fullmatch("[a-z0-9-]{3,80}[.]json", file.name)
            or file.stat().st_size > 4096
        ):
            raise ValueError("Expected a small JSON proposal")
        url = validate(json.loads(file.read_text(encoding="utf8"), object_pairs_hook=unique))
        if url in seen:
            raise ValueError("Duplicate proposal")
        seen.add(url)
    return len(seen)


if __name__ == "__main__":
    print(check(ROOT), "pending proposals checked offline")
