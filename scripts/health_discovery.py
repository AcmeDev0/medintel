"""Collect open Europe PMC discovery metadata. No full-text or validation claims."""

import json
import re
from pathlib import Path

import httpx

from scripts.collect_library import request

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
LIMIT = 2500
TARGET = 20000


def main():
    old = json.loads((ROOT / "discovery.json").read_text(encoding="utf8"))
    ids = set(json.loads((ROOT / "pairs.json").read_text())) | {p[0] for p in old}
    dois = {p[5].lower() for p in old}
    pmids = {p[6] for p in old}
    output = ROOT / "health.json"
    rows = json.loads(output.read_text(encoding="utf8"))
    ids.update(r[0] for r in rows)
    dois.update(r[5].lower() for r in rows)
    pmids.update(r[6] for r in rows)
    titles = {re.sub(r"\W", "", r[2].lower()) for r in rows + old}
    for phase in ("phase8", "phase9", "phase10i", "phase11"):
        for line in (
            (ROOT.parent / "corpus" / (phase + ".jsonl")).read_text(encoding="utf8").splitlines()
        ):
            rec = json.loads(line)
            ids.add(rec["id"])
            dois.add(rec["doi"].lower())
            pmids.add(rec["pmid"])
            titles.add(re.sub(r"\W", "", rec["title"].lower()))

    def save():
        tmp = output.with_suffix(".tmp")
        tmp.write_text(
            "["
            + ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in rows)
            + "]\n",
            encoding="utf8",
            newline="\n",
        )
        tmp.replace(output)

    with httpx.Client(
        timeout=50, headers={"User-Agent": "MedIntel/1.0 (github.com/AcmeDev0/medintel)"}
    ) as client:
        for index, (name, terms) in enumerate(
            [*TOPICS.items(), ("care", TOPICS["care"]), ("publichealth", TOPICS["publichealth"])]
        ):
            if len(rows) >= TARGET:
                break
            limit = TARGET if index >= len(TOPICS) else LIMIT
            query = " OR ".join(f'TITLE:"{term}"' for term in terms)
            base = f'({query}) AND OPEN_ACCESS:Y AND IN_EPMC:Y AND LANG:eng AND (LICENSE:"cc by" OR LICENSE:"cc0") AND FIRST_PDATE:[2020-01-01 TO 2026-12-31]'
            n = sum(r[1] == name for r in rows)
            for regional in (True, False):
                if len(rows) >= TARGET:
                    break
                q = base + (
                    " AND (TITLE_ABS:Africa OR TITLE_ABS:Nigeria OR TITLE_ABS:Ghana OR TITLE_ABS:Kenya OR TITLE_ABS:Uganda)"
                    if regional
                    else ""
                )
                cursor = "*"
                cap = min(limit, n + 500) if regional else limit
                if n >= cap:
                    continue
                for _ in range(15):
                    raw = request(
                        client,
                        "search",
                        params={
                            "query": q,
                            "format": "json",
                            "pageSize": 500,
                            "cursorMark": cursor,
                        },
                    )
                    data = json.loads(raw)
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
                        year = item.get("pubYear", "")
                        if not re.fullmatch(r"20[2-9]\d", year):
                            year = item.get("firstPublicationDate", "")[:4]
                        if not re.fullmatch(r"20[2-9]\d", year):
                            continue
                        norm = re.sub(r"\W", "", title.lower())
                        if norm in titles or not norm:
                            continue
                        titles.add(norm)
                        ids.add(key)
                        dois.add(doi)
                        pmids.add(pmid)
                        rows.append(
                            [
                                key,
                                name,
                                title,
                                item.get("journalTitle", ""),
                                year,
                                doi,
                                pmid,
                                regional,
                            ]
                        )
                        n += 1
                        if n >= cap or len(rows) >= TARGET:
                            break
                    save()
                    cursor = data.get("nextCursorMark")
                    if not cursor or n >= cap or len(rows) >= TARGET:
                        break
            print(name, n, flush=True)
    save()


if __name__ == "__main__":
    main()
