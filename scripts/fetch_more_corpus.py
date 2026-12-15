"""
Targeted official document discovery and download for MedIntel Corpus (Step 2).
Respects robots.txt and logs exact status/hashes for every fetched resource.
"""

import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urljoin, urlparse
from urllib.robotparser import RobotFileParser

import httpx
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "corpus" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

USER_AGENT = "MedIntelResearchBot/0.1 (Academic regulatory grounding)"
_ROBOTS: dict[str, RobotFileParser | None] = {}


def can_fetch(client: httpx.Client, url: str) -> tuple[bool, str]:
    parsed = urlparse(url)
    base = f"{parsed.scheme}://{parsed.netloc}"
    if base not in _ROBOTS:
        rp = RobotFileParser()
        try:
            r = client.get(f"{base}/robots.txt", timeout=httpx.Timeout(6.0, read=6.0))
            if r.status_code == 200:
                rp.parse(r.text.splitlines())
                _ROBOTS[base] = rp
            else:
                _ROBOTS[base] = None
        except Exception:
            _ROBOTS[base] = None
            return True, "robots_unavailable"
    rp = _ROBOTS[base]
    if rp is None:
        return True, "no_robots"
    ok = rp.can_fetch(USER_AGENT, url)
    return ok, "allowed" if ok else "disallowed"


def save_pdf_or_text(client: httpx.Client, doc_id: str, url: str, allow_html: bool = False) -> dict:
    print(f"[fetch] {doc_id} <- {url}", file=sys.stderr, flush=True)
    ok, rnote = can_fetch(client, url)
    if not ok:
        return {"doc_id": doc_id, "url": url, "status": "skipped_robots"}
    try:
        r = client.get(url, timeout=httpx.Timeout(12.0, read=35.0), follow_redirects=True)
        ct = r.headers.get("content-type", "")
        if r.status_code != 200:
            return {"doc_id": doc_id, "url": str(r.url), "status": f"http_{r.status_code}"}
        data = r.content
        is_pdf = data.lstrip().startswith(b"%PDF-")
        if not is_pdf and not allow_html:
            return {"doc_id": doc_id, "url": str(r.url), "status": "not_pdf", "content_type": ct, "bytes": len(data)}
        ext = ".pdf" if is_pdf else ".html"
        out = RAW_DIR / f"{doc_id}{ext}"
        out.write_bytes(data)
        res = {
            "doc_id": doc_id,
            "url": str(r.url),
            "status": "downloaded",
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "local_path": str(out.relative_to(ROOT)),
            "content_type": ct,
            "retrieved_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "robots": rnote,
        }
        if is_pdf:
            try:
                reader = PdfReader(str(out))
                res["pages"] = len(reader.pages)
                res["preview_p1"] = (reader.pages[0].extract_text() or "").strip()[:500]
            except Exception as exc:
                res["pdf_error"] = str(exc)
        return res
    except Exception as exc:
        return {"doc_id": doc_id, "url": url, "status": f"error:{type(exc).__name__}", "detail": str(exc)}


def query_nafdac_wp(client: httpx.Client) -> list[dict]:
    results = []
    # Query WordPress media & pages on nafdac.gov.ng for medical devices / reliance / PMS
    endpoints = [
        "https://nafdac.gov.ng/wp-json/wp/v2/media?search=medical+device&per_page=25",
        "https://nafdac.gov.ng/wp-json/wp/v2/media?search=reliance&per_page=20",
        "https://nafdac.gov.ng/wp-json/wp/v2/media?search=post+market&per_page=20",
    ]
    seen = set()
    for ep in endpoints:
        print(f"[wp] {ep}", file=sys.stderr, flush=True)
        try:
            r = client.get(ep, timeout=httpx.Timeout(10.0, read=15.0), follow_redirects=True)
            if r.status_code == 200:
                items = r.json()
                for item in items:
                    src = item.get("source_url", "")
                    title = (item.get("title") or {}).get("rendered", "")
                    if src and src not in seen:
                        seen.add(src)
                        results.append({
                            "title": title,
                            "url": src,
                            "date": item.get("date"),
                            "mime": item.get("mime_type"),
                        })
        except Exception as exc:
            results.append({"endpoint": ep, "error": f"{type(exc).__name__}: {exc}"})
    return results


def discover_subpage_pdfs(client: httpx.Client, url: str) -> list[str]:
    try:
        r = client.get(url, timeout=httpx.Timeout(10.0, read=15.0), follow_redirects=True)
        if r.status_code != 200:
            return [f"HTTP_{r.status_code}"]
        hrefs = re.findall(r'href=["\']([^"\']+)["\']', r.text, re.I)
        out = []
        for h in hrefs:
            full = urljoin(str(r.url), h)
            if ".pdf" in full.lower() and full not in out:
                out.append(full)
        return out[:50]
    except Exception as exc:
        return [f"ERR_{type(exc).__name__}"]


def fetch_europepmc_open(client: httpx.Client, query_str: str, doc_id: str) -> dict:
    url = f"https://www.ebi.ac.uk/europepmc/webservices/rest/search?query={quote(query_str)}&format=json&resultType=core&pageSize=3"
    print(f"[epmc] {doc_id}", file=sys.stderr, flush=True)
    try:
        r = client.get(url, timeout=15.0)
        data = r.json()
        hits = (data.get("resultList") or {}).get("result") or []
        if not hits:
            return {"doc_id": doc_id, "status": "no_hits"}
        top = hits[0]
        pmcid = top.get("pmcid")
        info = {
            "doc_id": doc_id,
            "title": top.get("title"),
            "pmid": top.get("pmid"),
            "pmcid": pmcid,
            "doi": top.get("doi"),
            "pubYear": top.get("pubYear"),
            "journal": top.get("journalTitle"),
            "isOpenAccess": top.get("isOpenAccess"),
        }
        if pmcid and top.get("isOpenAccess") == "Y":
            xml_url = f"https://www.ebi.ac.uk/europepmc/webservices/rest/{pmcid}/fullTextXML"
            xr = client.get(xml_url, timeout=20.0)
            if xr.status_code == 200 and "<article" in xr.text:
                out = RAW_DIR / f"{doc_id}.xml"
                out.write_bytes(xr.content)
                info["xml_url"] = xml_url
                info["local_path"] = str(out.relative_to(ROOT))
                info["sha256"] = hashlib.sha256(xr.content).hexdigest()
                info["bytes"] = len(xr.content)
                info["status"] = "downloaded_xml"
                info["retrieved_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                return info
        info["status"] = "metadata_only"
        return info
    except Exception as exc:
        return {"doc_id": doc_id, "status": f"error:{type(exc).__name__}"}


def main() -> None:
    report = {}
    with httpx.Client(headers={"User-Agent": USER_AGENT}) as client:
        # 1. Direct confirmed PDFs / HTML pages
        direct = [
            ("ndpc_gaid_2025", "https://ndpc.gov.ng/wp-content/uploads/2025/07/NDP-ACT-GAID-2025-MARCH-20TH.pdf", False),
            ("ndpc_privacy_by_design_2025", "https://ndpc.gov.ng/wp-content/uploads/2025/11/NDPC_DIAL-White-Paper-Privacy-by-Design-in-Early-Stage-Innovation-.pdf", False),
            ("imdrf_n88_gmlp_2025", "https://www.imdrf.org/sites/default/files/2025-02/IMDRF_AIML%20WG_GMLP_N88%20Final.pdf", False),
            ("fda_gmlp_principles_page", "https://www.fda.gov/medical-devices/artificial-intelligence-enabled-medical-devices/good-machine-learning-practice-medical-device-development-guiding-principles", True),
            ("fda_pccp_principles_page", "https://www.fda.gov/medical-devices/artificial-intelligence-enabled-medical-devices/predetermined-change-control-plans-machine-learning-enabled-medical-devices-guiding-principles", True),
            ("fda_aiml_samd_page", "https://www.fda.gov/medical-devices/software-medical-device-samd/artificial-intelligencemachine-learning-based-software-medical-device-samd-action-plan", True),
        ]
        report["downloads"] = [save_pdf_or_text(client, d, u, h) for d, u, h in direct]

        # 2. NAFDAC WP media search
        report["nafdac_wp_media"] = query_nafdac_wp(client)

        # 3. Check NDPC & NHREC pages for Act / Code PDFs
        report["ndpc_resources"] = discover_subpage_pdfs(client, "https://ndpc.gov.ng/resources/")
        report["ndpc_laws"] = discover_subpage_pdfs(client, "https://ndpc.gov.ng/laws-policies/")
        report["nhrec_guidelines"] = discover_subpage_pdfs(client, "https://nhrec.gov.ng/guidelines/")

        # 4. EuropePMC open-access AI reporting guidelines
        report["reporting_guidelines"] = [
            fetch_europepmc_open(client, 'DOI:"10.1136/bmj-2023-078378"', "tripod_ai_2024"),
            fetch_europepmc_open(client, '"DECIDE-AI" "reporting guideline" "BMJ" OR "Nature Medicine"', "decide_ai_2022"),
            fetch_europepmc_open(client, '"Checklist for Artificial Intelligence in Medical Imaging" "CLAIM"', "claim_2020_2024"),
        ]

    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
