"""
MedIntel Corpus Fetcher & Provenance Verifier.
Checks robots.txt, downloads official regulatory documents into corpus/raw/,
computes SHA-256 hashes, and extracts initial pages for human verification.
"""

import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import httpx
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "corpus" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

USER_AGENT = "MedIntelResearchBot/0.1 (Academic regulatory grounding; +https://github.com/AcmeDev0/medintel)"

# Official candidate sources discovered via search and MedIntel_Agent_Brief.md
CANDIDATES = [
    {
        "doc_id": "nafdac_grouping_2025",
        "url": "https://www.nafdac.gov.ng/wp-content/uploads/Files/Resources/Guidelines/VBM_R&R/2025-2030/Guidelines-for-General-Grouping-of-Medical-Devices-Including-In-Vitro-Diagnostics.pdf",
    },
    {
        "doc_id": "pcn_devices_2026",
        "url": "https://pcn.gov.ng/wp-content/uploads/2026/07/Medical-Devices-Regulations-2026.pdf",
    },
    {
        "doc_id": "imdrf_samd_n41_2017",
        "url": "https://www.imdrf.org/sites/default/files/docs/imdrf/final/technical/imdrf-tech-170921-samd-clinical-evaluation_en.pdf",
    },
    {
        "doc_id": "imdrf_samd_n10_2013",
        "url": "https://www.imdrf.org/sites/default/files/docs/imdrf/final/technical/imdrf-tech-131209-samd-key-definitions-140901.pdf",
    },
    {
        "doc_id": "imdrf_samd_n12_2014",
        "url": "https://www.imdrf.org/sites/default/files/docs/imdrf/final/technical/imdrf-tech-140918-samd-framework-risk-categorization-141013.pdf",
    },
    {
        "doc_id": "imdrf_samd_n23_2015",
        "url": "https://www.imdrf.org/sites/default/files/docs/imdrf/final/technical/imdrf-tech-151002-samd-qms.pdf",
    },
    {
        "doc_id": "who_ai_ethics_2021",
        "url": "https://iris.who.int/bitstream/handle/10665/341996/9789240029200-eng.pdf?sequence=1",
    },
    {
        "doc_id": "who_gmrf_trs1003",
        "url": "https://www.gmp-compliance.org/files/guidemgr/who_trs1003_annex4.pdf",
    },
]

# Official listing pages to discover direct PDF links cleanly
DISCOVERY_PAGES = [
    ("nafdac_guidelines", "https://www.nafdac.gov.ng/resources/guidelines/"),
    ("nafdac_regulations", "https://www.nafdac.gov.ng/resources/regulations/"),
    ("imdrf_docs", "https://www.imdrf.org/documents"),
    ("fda_gmlp", "https://www.fda.gov/medical-devices/software-medical-device-samd/good-machine-learning-practice-medical-device-development-guiding-principles"),
    ("fda_pccp", "https://www.fda.gov/regulatory-information/search-fda-guidance-documents/marketing-submission-recommendations-predetermined-change-control-plan-artificial-intelligence-enabled"),
    ("fda_pccp_principles", "https://www.fda.gov/medical-devices/software-medical-device-samd/predetermined-change-control-plans-machine-learning-enabled-medical-devices-guiding-principles"),
    ("eu_ai_act", "https://eur-lex.europa.eu/legal-content/EN/TXT/PDF/?uri=OJ:L_202401689"),
    ("eu_mdr", "https://eur-lex.europa.eu/legal-content/EN/TXT/PDF/?uri=CELEX:32017R0745"),
    ("ndpc_docs", "https://ndpc.gov.ng/"),
    ("plac_laws", "https://placng.org/i/documents/"),
    ("nhrec_portal", "https://nhrec.gov.ng/"),
]


_ROBOTS_CACHE: dict[str, RobotFileParser | None] = {}


def can_fetch(client: httpx.Client, url: str) -> tuple[bool, str]:
    parsed = urlparse(url)
    base = f"{parsed.scheme}://{parsed.netloc}"
    if base not in _ROBOTS_CACHE:
        robots_url = f"{base}/robots.txt"
        rp = RobotFileParser()
        try:
            resp = client.get(robots_url, timeout=httpx.Timeout(6.0, read=8.0))
            if resp.status_code == 200:
                rp.parse(resp.text.splitlines())
                _ROBOTS_CACHE[base] = rp
            else:
                _ROBOTS_CACHE[base] = None
        except Exception as exc:
            _ROBOTS_CACHE[base] = None
            return True, f"robots_unavailable:{type(exc).__name__}"
    rp = _ROBOTS_CACHE[base]
    if rp is None:
        return True, "no_robots_rules"
    allowed = rp.can_fetch(USER_AGENT, url)
    return allowed, "allowed" if allowed else "disallowed_by_robots"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def inspect_pdf(path: Path) -> dict:
    try:
        reader = PdfReader(str(path))
        num_pages = len(reader.pages)
        preview = []
        for i in range(min(3, num_pages)):
            txt = (reader.pages[i].extract_text() or "").strip()
            if txt:
                preview.append(f"[p.{i+1}] {txt[:600]}")
        return {"pages": num_pages, "preview": "\n".join(preview)}
    except Exception as exc:
        return {"pages": 0, "error": str(exc), "preview": ""}


def download_candidate(client: httpx.Client, doc_id: str, url: str) -> dict:
    print(f"[candidate] {doc_id} -> {url}", file=sys.stderr, flush=True)
    allowed, robot_note = can_fetch(client, url)
    if not allowed:
        return {"doc_id": doc_id, "url": url, "status": "skipped_robots", "note": robot_note}
    try:
        resp = client.get(url, timeout=httpx.Timeout(10.0, read=25.0), follow_redirects=True)
        ct = resp.headers.get("content-type", "")
        if resp.status_code != 200:
            return {
                "doc_id": doc_id,
                "url": str(resp.url),
                "status": f"http_{resp.status_code}",
                "content_type": ct,
            }
        data = resp.content
        is_pdf = data.lstrip().startswith(b"%PDF-")
        ext = ".pdf" if is_pdf else ".html"
        out_path = RAW_DIR / f"{doc_id}{ext}"
        out_path.write_bytes(data)
        info = {
            "doc_id": doc_id,
            "url": str(resp.url),
            "status": "downloaded",
            "bytes": len(data),
            "sha256": sha256_bytes(data),
            "local_path": str(out_path.relative_to(ROOT)),
            "content_type": ct,
            "retrieved_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "robots": robot_note,
        }
        if is_pdf:
            info["pdf"] = inspect_pdf(out_path)
        return info
    except Exception as exc:
        return {"doc_id": doc_id, "url": url, "status": f"error:{type(exc).__name__}", "detail": str(exc)}


def discover_links(client: httpx.Client) -> dict:
    found = {}
    keywords = re.compile(r"(device|ivd|samd|software|reliance|post.?market|pms|gmp|grouping|ai|machine.?learning|pccp|data.?protection|ethics|nhrec|ndpa|2024|2025|2026)", re.I)
    for name, url in DISCOVERY_PAGES:
        print(f"[discover] {name} -> {url}", file=sys.stderr, flush=True)
        allowed, robot_note = can_fetch(client, url)
        if not allowed:
            found[name] = {"status": "skipped_robots", "url": url}
            continue
        try:
            resp = client.get(url, timeout=httpx.Timeout(10.0, read=20.0), follow_redirects=True)
            if resp.status_code != 200:
                found[name] = {"status": f"http_{resp.status_code}", "url": str(resp.url)}
                continue
            ct = resp.headers.get("content-type", "")
            if resp.content.lstrip().startswith(b"%PDF-"):
                out_path = RAW_DIR / f"{name}.pdf"
                out_path.write_bytes(resp.content)
                found[name] = {
                    "status": "direct_pdf_downloaded",
                    "url": str(resp.url),
                    "bytes": len(resp.content),
                    "sha256": sha256_bytes(resp.content),
                    "pdf": inspect_pdf(out_path),
                }
                continue
            hrefs = re.findall(r'href=["\']([^"\']+)["\']', resp.text, re.I)
            pdfs = []
            for h in hrefs:
                full = urljoin(str(resp.url), h)
                if (".pdf" in full.lower() or "/media/" in full.lower()) and keywords.search(full):
                    if full not in pdfs:
                        pdfs.append(full)
            found[name] = {"status": "ok", "url": str(resp.url), "content_type": ct, "pdf_links": pdfs[:40]}
        except Exception as exc:
            found[name] = {"status": f"error:{type(exc).__name__}", "detail": str(exc)}
    return found


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    headers = {"User-Agent": USER_AGENT}
    with httpx.Client(headers=headers) as client:
        results = {}
        if mode in ("all", "candidates"):
            results["candidates"] = [download_candidate(client, c["doc_id"], c["url"]) for c in CANDIDATES]
        if mode in ("all", "discover"):
            results["discover"] = discover_links(client)
    print(json.dumps(results, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
