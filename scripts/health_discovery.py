"""Collect open Europe PMC discovery metadata. No full-text or validation claims."""

import json
import re
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1] / "beta"
TOPICS = {
    "prosthetics": ["prosthetic limb", "prosthesis", "prostheses", "myoelectric", "orthosis"],
    "materials": ["biomaterials", "biocompatibility", "tissue engineering", "biomedical implant"],
    "development": ["medical device", "biosensor", "wearable sensor", "point-of-care"],
    "delivery": ["drug delivery", "controlled release", "drug carriers"],
    "discovery": ["drug discovery", "lead optimization", "drug repurposing"],
    "pharmacy": ["pharmaceutical", "clinical pharmacy", "pharmacovigilance"],
    "publichealth": ["public health", "population health", "health equity"],
    "care": ["healthcare", "health systems", "primary care"],
}
LIMIT = 375
API = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"


def main():
    old = json.loads((ROOT / "discovery.json").read_text(encoding="utf8"))
    ids = set(json.loads((ROOT / "pairs.json").read_text())) | {p[0] for p in old}
    dois = {p[5].lower() for p in old}
    pmids = {p[6] for p in old}
    rows = []
    with httpx.Client(
        timeout=50, headers={"User-Agent": "MedIntel/1.0 (github.com/AcmeDev0/medintel)"}
    ) as client:
        for name, terms in TOPICS.items():
            query = " OR ".join(f'TITLE:"{term}"' for term in terms)
            base = f'({query}) AND OPEN_ACCESS:Y AND IN_EPMC:Y AND LANG:eng AND (LICENSE:"cc by" OR LICENSE:"cc0") AND FIRST_PDATE:[2020-01-01 TO 2026-12-31]'
            n = 0
            for regional in (True, False):
                q = base + (
                    " AND (TITLE_ABS:Africa OR TITLE_ABS:Nigeria OR TITLE_ABS:Ghana OR TITLE_ABS:Kenya OR TITLE_ABS:Uganda)"
                    if regional
                    else ""
                )
                cursor = "*"
                for _ in range(1 if regional else 4):
                    r = client.get(
                        API,
                        params={
                            "query": q,
                            "format": "json",
                            "pageSize": 500,
                            "cursorMark": cursor,
                        },
                    )
                    r.raise_for_status()
                    data = r.json()
                    for item in data["resultList"]["result"]:
                        key = item.get("pmcid", "")
                        pmid = item.get("pmid", "")
                        doi = item.get("doi", "").lower()
                        title = item.get("title", "")
                        if (
                            not re.fullmatch(r"PMC[1-9]\d{0,11}", key)
                            or key in ids
                            or not pmid.isdigit()
                            or pmid in pmids
                            or not doi.startswith("10.")
                            or doi in dois
                        ):
                            continue
                        if not title or re.search(
                            r"retract|correction|erratum|withdrawn|expression of concern",
                            title + " " + item.get("pubType", ""),
                            re.I,
                        ):
                            continue
                        ids.add(key)
                        dois.add(doi)
                        pmids.add(pmid)
                        rows.append(
                            [
                                key,
                                name,
                                title,
                                item.get("journalTitle", ""),
                                item["pubYear"],
                                doi,
                                pmid,
                                regional,
                            ]
                        )
                        n += 1
                        if n >= (100 if regional else LIMIT):
                            break
                    cursor = data.get("nextCursorMark")
                    if not cursor or n >= (100 if regional else LIMIT):
                        break
            print(name, n, flush=True)
    (ROOT / "health.json").write_text(
        json.dumps(rows, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main()
