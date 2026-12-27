"""Extend the frozen 500, prioritizing African literature, with 400 additions per field."""
import json
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import httpx

from app.services.catalogue import phase8
from scripts import collect_library as c

ROOT = c.ROOT / "phase9-discovery"
TARGET = 500
AFRICA = '(TITLE_ABS:Africa OR TITLE_ABS:African OR TITLE_ABS:(' + " OR ".join(
    '"'+term+'"' for term in "Nigeria|Ghana|Benin|Burkina Faso|Cape Verde|Cabo Verde|Gambia|Guinea|Guinea-Bissau|Ivory Coast|Côte d'Ivoire|Liberia|Mali|Niger|Senegal|Sierra Leone|Togo|Egypt|Tunisia|Morocco|Libya|Algeria|Sudan|Mauritania|Ethiopia|Kenya|Uganda|Tanzania|Rwanda|Burundi|Somalia|South Sudan|Djibouti|Eritrea|Seychelles|Comoros|Mauritius|Madagascar|Cameroon|Chad|Congo|Gabon|Central African Republic|Equatorial Guinea|São Tomé and Príncipe|Angola|Botswana|Eswatini|Lesotho|Malawi|Mozambique|Namibia|South Africa|Zambia|Zimbabwe".split("|")
) + '))'
QUERIES = {
    **c.DOMAINS,
    "devices": '(TITLE:"medical device" OR TITLE:"wearable" OR TITLE:"pulse oximeter" OR TITLE:"biosensor" OR TITLE:"stethoscope" OR TITLE:"point-of-care device" OR TITLE:"infant incubator" OR TITLE:"prosthetic" OR TITLE:"portable ultrasound") AND (TITLE_ABS:validation OR TITLE_ABS:development OR TITLE_ABS:design OR TITLE_ABS:monitoring) AND (TITLE_ABS:health OR TITLE_ABS:patient* OR TITLE_ABS:clinical)',
    "imaging": '(TITLE_ABS:"deep learning" OR TITLE_ABS:"artificial intelligence" OR TITLE_ABS:"machine learning") AND (TITLE:radiograph* OR TITLE:"chest x-ray" OR TITLE:mammography OR TITLE:ultrasound OR TITLE:"medical imaging" OR TITLE:"magnetic resonance imaging" OR TITLE:"computed tomography" OR TITLE:"diagnostic imaging" OR TITLE:MRI)',
    "neonatal": '(TITLE:phototherapy OR TITLE:jaundice OR TITLE:"kangaroo mother care" OR TITLE:"newborn care" OR TITLE:"neonatal care" OR TITLE:"neonatal intensive care" OR TITLE:"neonatal resuscitation" OR TITLE:"neonatal mortality") AND (TITLE_ABS:neonatal OR TITLE_ABS:newborn OR TITLE_ABS:neonates)',
}


def pages(client, domain, regional):
    query = f'({QUERIES[domain]}) AND {c.FILTER}' + (f' AND {AFRICA}' if regional else '')
    cursor = "*"
    for _ in range(8):
        result = json.loads(c.request(client, "search", {"query": query, "format": "json",
                            "pageSize": 250, "cursorMark": cursor, "resultType": "lite"}))
        print(domain, regional, result["hitCount"], flush=True)
        for r in result["resultList"]["result"]:
            if (re.fullmatch(r"PMC[1-9][0-9]{0,11}", r.get("pmcid") or "") and r.get("pmid")
                    and not c.BLOCK.search((r.get("title") or "") + " " + (r.get("pubType") or ""))):
                yield r
        if not result.get("nextCursorMark") or cursor == result["nextCursorMark"]:
            break
        cursor = result["nextCursorMark"]


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    c.ROOT = ROOT
    rows = phase8() + list(c.records())
    seen = set().union(*(c.keys(r) | {"pmid:"+r["pmid"]} for r in rows))
    counts = Counter(r["domain"] for r in rows)
    regional_counts = Counter(r["domain"] for r in rows if r["regional_query"])
    tried = c.OFF_TOPIC.copy()
    with httpx.Client(timeout=20, headers={"User-Agent":"MedIntel-Library/1.0 (github.com/AcmeDev0/medintel)"}) as client, ThreadPoolExecutor(12) as pool:
        def fetch(row):
            try:
                return c.download(client, row["pmcid"])
            except (httpx.HTTPError, ValueError, KeyError):
                return None

        for regional in (True, False):
            for domain in QUERIES:
                try:
                    queue = pages(client, domain, regional)
                    while counts[domain] < TARGET:
                        need = min(48, TARGET-counts[domain], 300-regional_counts[domain] if regional else TARGET)
                        if need <= 0:
                            break
                        batch = []
                        for row in queue:
                            key = row["pmcid"]
                            if key in tried or "id:"+key in seen or "pmid:"+row["pmid"] in seen:
                                continue
                            tried.add(key)
                            batch.append(row)
                            if len(batch) >= need:
                                break
                        if not batch:
                            break
                        for row, raw in zip(batch, pool.map(fetch, batch), strict=True):
                            try:
                                if not raw:
                                    raise ValueError("access or download")
                                record = c.identify(raw, row, domain, regional)
                                ids = c.keys(record) | {"pmid:"+record["pmid"]}
                                if not record["doi"] or ids & seen:
                                    raise ValueError("missing DOI or duplicate")
                            except ValueError as exc:
                                with (ROOT / "excluded.log").open("a", encoding="utf8") as log:
                                    print(row["pmcid"], domain, str(exc)[:100], file=log)
                                continue
                            c.save(record, raw)
                            seen.update(ids)
                            counts[domain] += 1
                            regional_counts[domain] += int(regional)
                        print(domain, counts[domain], sum(counts.values()), flush=True)
                except (httpx.HTTPError, ValueError, KeyError) as exc:
                    print(domain, type(exc).__name__, str(exc)[:80])
    print(counts)
    if counts != dict.fromkeys(QUERIES, TARGET):
        raise SystemExit("Incomplete acquisition")


if __name__ == "__main__":
    main()
