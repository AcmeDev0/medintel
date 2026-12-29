"""Build a public title index without changing the vector benchmark."""

import json
import re
from pathlib import Path

import httpx

from scripts.collect_library import BASE, BLOCK, FILTER

ROOT = Path(__file__).resolve().parents[1]
TOPICS = {
    "informatics": "TITLE:bioinformatics AND (TITLE_ABS:patient* OR TITLE_ABS:cancer)",
    "pharmacy": 'TITLE:"medication adherence" OR TITLE:"pharmaceutical care"',
    "delivery": 'TITLE:"drug delivery" AND (TITLE_ABS:clinical OR TITLE_ABS:patient*)',
    "discovery": 'TITLE:"drug discovery" OR TITLE:"drug repurposing"',
}


def main():
    seen = set()
    for name in ["phase8", "phase9", "phase10i", "phase11"]:
        for line in (ROOT / f"corpus/{name}.jsonl").read_text(encoding="utf8").splitlines():
            row = json.loads(line)
            seen.update([row["id"], row.get("doi", "").lower(), row.get("pmid")])
    rows = []
    with httpx.Client(timeout=75, transport=httpx.HTTPTransport(retries=3)) as client:
        for domain, topic in TOPICS.items():
            cursor = "*"
            remaining = 550
            while remaining:
                response = client.get(
                    BASE + "search",
                    params={
                        "query": f"({topic}) AND {FILTER} AND SRC:MED",
                        "format": "json",
                        "pageSize": 500,
                        "cursorMark": cursor,
                        "resultType": "lite",
                    },
                )
                response.raise_for_status()
                data = response.json()
                for item in data["resultList"]["result"]:
                    pid = item.get("pmcid", "")
                    doi = item.get("doi", "").lower()
                    pmid = item.get("pmid", "")
                    title = re.sub("<[^>]*>", "", item.get("title", "")).strip()
                    if (
                        not re.fullmatch("PMC[0-9]+", pid)
                        or not doi
                        or not pmid
                        or not title
                        or BLOCK.search(title)
                        or seen.intersection([pid, doi, pmid])
                        or not item.get("journalTitle")
                        or not item.get("pubYear")
                    ):
                        continue
                    seen.update([pid, doi, pmid])
                    rows.append(
                        [pid, domain, title, item["journalTitle"], item["pubYear"], doi, pmid]
                    )
                    remaining -= 1
                    if not remaining:
                        break
                print(domain, remaining, flush=True)
                if remaining and (
                    not data.get("nextCursorMark") or cursor == data["nextCursorMark"]
                ):
                    raise ValueError("Insufficient papers")
                cursor = data.get("nextCursorMark")
    (ROOT / "beta/discovery.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main()
