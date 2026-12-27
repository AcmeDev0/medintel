"""Build a local, resumable Europe PMC sample. No database, AI or cloud writes."""
import argparse
import hashlib
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

import httpx
from defusedxml import ElementTree

from app.services import pmc
from app.services.catalogue import ROOT, manifest, snapshot_id

TARGET = 100  # Historical discovery quota. Restore always uses the current manifests.
BASE = "https://www.ebi.ac.uk/europepmc/webservices/rest/"
DOMAINS = {
    "neonatal": '(TITLE:"phototherapy" OR TITLE:"neonatal jaundice" OR TITLE:"kangaroo mother care" OR TITLE:"neonatal care" OR TITLE:"newborn care") AND (TITLE_ABS:neonatal OR TITLE_ABS:newborn OR TITLE_ABS:neonates)',
    "imaging": '(TITLE:"deep learning" OR TITLE:"artificial intelligence" OR TITLE:"machine learning") AND (TITLE:radiograph* OR TITLE:"chest x-ray" OR TITLE:mammography OR TITLE:ultrasound OR TITLE:"medical imaging" OR TITLE:"magnetic resonance imaging" OR TITLE:"computed tomography")',
    "devices": '(TITLE:"medical device" OR TITLE:"low-cost" OR TITLE:"wearable device" OR TITLE:"point-of-care device") AND (TITLE:development OR TITLE:design OR TITLE:validation OR TITLE:prototype OR TITLE:monitoring) AND (TITLE_ABS:patient* OR TITLE_ABS:clinical OR TITLE_ABS:hospital*)',
    "digital": '(TITLE:"digital health" OR TITLE:"electronic health records" OR TITLE:"health informatics" OR TITLE:"mobile health" OR TITLE:telemedicine OR TITLE:mhealth)',
    "maternal": '(TITLE:"maternal health" OR TITLE:"maternal and child health" OR TITLE:"antenatal care" OR TITLE:"child health" OR TITLE:"maternal mortality")',
}
DEVICE_SUPPLEMENT = '(TITLE:"electronic stethoscope" OR TITLE:"digital stethoscope") AND (TITLE_ABS:validation OR TITLE_ABS:design OR TITLE_ABS:development)'
AFRICA = "(TITLE_ABS:Nigeria OR TITLE_ABS:Ghana OR TITLE_ABS:Kenya OR TITLE_ABS:Uganda OR TITLE_ABS:Ethiopia OR TITLE_ABS:Tanzania OR TITLE_ABS:Malawi OR TITLE_ABS:Senegal OR TITLE_ABS:Rwanda OR TITLE_ABS:Africa)"
FILTER = 'OPEN_ACCESS:Y AND IN_EPMC:Y AND LANG:eng AND (LICENSE:"cc by" OR LICENSE:"cc0") AND FIRST_PDATE:[2015-01-01 TO 2025-12-31]'
BLOCK = re.compile(r"\b(correction|corrigendum|erratum|retraction|retracted|withdrawn|expression of concern|editorial|protocol)\b", re.I)


# Manual title screen. Generic databases, analytical methods, urban air,
# teaching modules, reagents and screening strategies are outside device scope.
OFF_TOPIC = {"PMC11676497", "PMC12433368", "PMC7071408", "PMC8676635", "PMC9143422", "PMC9500221", "PMC6720279", "PMC6224154"}


def request(client, path, params=None, *, base=BASE):
    for attempt in range(4 if base == BASE else 2):
        try:
            with client.stream("GET", base + path, params=params) as res:
                res.raise_for_status()
                data = bytearray()
                for block in res.iter_bytes():
                    data.extend(block)
                    if len(data) > 10 * 1024 * 1024:
                        raise ValueError("response too large")
                return bytes(data)
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code not in {429, 500, 502, 503, 504}:
                raise
            delay = exc.response.headers.get("retry-after", "")
            time.sleep(int(delay) if delay.isdigit() else 2 ** (attempt + 1))
        except httpx.TransportError:
            time.sleep(2 ** attempt)
    raise ValueError("provider unavailable")


def candidates(client, domain, regional, supplement=False):
    terms = DEVICE_SUPPLEMENT if supplement else DOMAINS[domain]
    query = f"({terms}) AND {FILTER}" + (f" AND {AFRICA}" if regional else "")
    raw = request(client, "search", {"query": query, "format": "json", "pageSize": 250, "resultType": "lite"})
    result = json.loads(raw)
    print(domain, "regional" if regional else "global", result["hitCount"], flush=True)
    return [r for r in result["resultList"]["result"] if re.fullmatch(r"PMC[1-9][0-9]{0,11}", r.get("pmcid") or "")
            and not BLOCK.search(r.get("title", "") + " " + (r.get("pubType") or ""))]


def normalize(text):
    return re.sub(r"[\W_]+", "", text.casefold())


def identify(raw, row, domain, regional):
    key = row["pmcid"]
    if key in OFF_TOPIC:
        raise ValueError("outside scope")
    metadata, sections = pmc.parse(raw, key)
    article = ElementTree.fromstring(raw)
    if article.get("article-type") not in {"research-article", "review-article", "systematic-review", "case-report"}:
        raise ValueError("article type")
    if BLOCK.search(metadata["title"]) or sum(len(body) for page, body in sections
            if metadata["sections"][page - 1] != "Abstract") < 4000:
        raise ValueError("short body or excluded title")
    if row.get("pmid") and article.findtext("./front/article-meta/article-id[@pub-id-type='pmid']") != row["pmid"]:
        raise ValueError("PubMed ID mismatch")
    doi = (metadata.get("doi") or row.get("doi") or "").strip().lower()
    if doi and row.get("doi") and doi != row["doi"].strip().lower():
        raise ValueError("DOI mismatch")
    return {"id": key, "domain": domain, "title": metadata["title"], "doi": doi,
            "year": row.get("pubYear"), "pmid": row.get("pmid", ""), "journal": row.get("journalTitle", ""),
            "license": metadata["rights"].split(" · ")[-1], "url": metadata["url"],
            "sha256": hashlib.sha256(raw).hexdigest(), "regional_query": regional,
            "retrieved": datetime.now(UTC).date().isoformat()}


def keys(record):
    return {k + ":" + v for k, v in {"id": record["id"], "doi": record["doi"],
            "title": normalize(record["title"]), "hash": record["sha256"]}.items() if v}


def records():
    for path in sorted(ROOT.glob("PMC*.json")):
        yield json.loads(path.read_text(encoding="utf8"))


def save(record, raw):
    path = ROOT / record["id"]
    path.with_suffix(".xml").write_bytes(raw)
    path.with_suffix(".tmp").write_text(json.dumps(record, ensure_ascii=False), encoding="utf8")
    path.with_suffix(".tmp").replace(path.with_suffix(".json"))


def download(client, key, *, status_only=False):
    if not re.fullmatch(r"PMC[1-9][0-9]{0,11}", key):
        raise ValueError("invalid ID")
    base = "https://pmc-oa-opendata.s3.amazonaws.com/"
    stem = f"{key}.1/{key}.1"
    info = json.loads(request(client, stem + ".json", base=base))
    if (info["pmcid"] != key or info["is_retracted"] is not False
            or info["is_pmc_openaccess"] is not True or info["license_code"] not in {"CC BY", "CC0"}):
        raise ValueError("PMC status or rights")
    return None if status_only else request(client, stem + ".xml", base=base)


def collect():
    ROOT.mkdir(parents=True, exist_ok=True)
    selected = list(records())
    seen = set().union(*(keys(r) for r in selected))
    attempted = OFF_TOPIC.copy()
    with httpx.Client(timeout=15, headers={"User-Agent": "MedIntel-Library/1.0 (github.com/AcmeDev0/medintel)"}) as client:
        def fetch(row):
            try:
                return download(client, row["pmcid"])
            except (httpx.HTTPError, ValueError, KeyError):
                return b""

        with ThreadPoolExecutor(max_workers=12) as pool:
            for regional, supplement in ((True, False), (False, False), (False, True)):
                for domain in (["devices"] if supplement else DOMAINS):
                    count = sum(r["domain"] == domain for r in selected)
                    goal = 35 if regional else TARGET
                    if count >= goal:
                        continue
                    try:
                        rows = candidates(client, domain, regional, supplement)
                    except (ValueError, httpx.HTTPError) as exc:
                        print(domain, str(exc)[:120])
                        continue
                    queue = [r for r in rows if "id:" + r["pmcid"] not in seen and r["pmcid"] not in attempted]
                    while queue and count < goal:
                        n = min(36, goal - count)
                        batch, queue = queue[:n], queue[n:]
                        for row, raw in zip(batch, pool.map(fetch, batch), strict=True):
                            key = row["pmcid"]
                            try:
                                if not raw:
                                    raise ValueError("download or PMC status check failed")
                                attempted.add(key)
                                record = identify(raw, row, domain, regional)
                                if keys(record) & seen:
                                    raise ValueError("duplicate")
                            except ValueError as exc:
                                with (ROOT / "excluded.log").open("a", encoding="utf8") as log:
                                    print(key, domain, str(exc)[:120], file=log)
                                continue
                            save(record, raw)
                            selected.append(record)
                            seen.update(keys(record))
                            count += 1
                        print(domain, count, "total", len(selected), flush=True)
                        time.sleep(0.6)
    if len(selected) != len(DOMAINS) * TARGET:
        raise SystemExit("Incomplete acquisition. Inspect exclusions before continuing.")


def restore():
    """Check live PMC status even on resume. Never silently replace changed articles."""
    ROOT.mkdir(parents=True, exist_ok=True)
    rows = manifest()
    status = ROOT / "status.json"
    status.write_text("{}", encoding="utf8")
    with httpx.Client(timeout=20, headers={"User-Agent": "MedIntel-Library/1.0 (github.com/AcmeDev0/medintel)"}) as client:
        def check(row):
            key = row["id"]
            path = ROOT / (key + ".xml")
            try:
                cached = path.is_file()
                raw = download(client, key, status_only=cached)
                if cached:
                    raw = path.read_bytes()
                if hashlib.sha256(raw).hexdigest() != row["sha256"]:
                    raise ValueError("XML changed")
                parsed = identify(raw, {**row, "pmcid": key, "pubYear": row["year"],
                                        "journalTitle": row["journal"]}, row["domain"], row["regional_query"])
                if {**parsed, "retrieved": row["retrieved"]} != row:
                    raise ValueError("metadata changed")
                if not cached:
                    save(row, raw)
            except (OSError, ValueError, httpx.HTTPError, KeyError) as exc:
                print(key, str(exc)[:120], flush=True)
                return key
            return None

        with ThreadPoolExecutor(max_workers=8) as pool:
            errors = [key for key in pool.map(check, rows.values()) if key]
    if errors:
        raise SystemExit(f"{len(errors)} unavailable or changed papers. Review before use.")
    pending = status.with_suffix(".tmp")
    pending.write_text(json.dumps({"snapshot": snapshot_id(rows), "checked": datetime.now(UTC).isoformat()}),
                       encoding="utf8")
    pending.replace(status)
    print(f"{len(rows)} XML hashes, licences and PMC status checks passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--discover", action="store_true", help="Sample current search results instead of restoring the frozen set.")
    if parser.parse_args().discover:
        ROOT = ROOT / "phase8-discovery"
        collect()
    else:
        restore()
