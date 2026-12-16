"""Select research candidates from FDA's public catalog, never approve evidence.

Selection is title-based triage with transparent topic rules, not expert curation.
The persisted catalog holds original links so selection can be inspected offline.
"""

import html
import json
import re
from datetime import datetime
from html.parser import HTMLParser
from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser

import httpx

from scripts.expand_corpus import AGENT, ROOT, allowed_url, bounded_get

FEED = "https://www.fda.gov/files/api/datatables/static/search-for-guidance.json"
TOPICS = {
    "ai_ml": r"artificial intelligence|machine learning",
    "software_cybersecurity": r"software|cybersecurity|computerized|computer software|human factors",
    "computational_modeling": r"computational|model-informed|physiologically|population pharmacokinetic|exposure.response|pharmacometric",
    "data_real_world": r"real.world|electronic health|digital health|data standard|data integrity|electronic record|electronic source|electronic system",
    "trial_design_statistics": r"adaptive design|bayesian|statistical|estimand|multiplicity|multiple endpoints|randomized|master protocol|external.{0,15}control",
    "pharmaceutical_methods": r"bioavailability|bioequivalence|pharmacokinetic|pharmacodynamic|bioanalytical|dissolution|in vitro.*in vivo",
    "genomics_biomarkers": r"pharmacogen|genomic|bioinformatic|biomarker|sequencing|companion diagnostic",
    "clinical_research": r"clinical trial|clinical stud|good clinical practice|informed consent|investigator|institutional review board",
}


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.urls.extend(value for key, value in attrs if key == "href" and value)


def links(markup):
    parser = Links()
    parser.feed(markup)
    return parser.urls


def select_candidates(rows, existing, per_topic=22):
    """Exclude veterinary/food material and balance topics instead of padding counts."""
    known_urls = {str(row["url"]).split("#")[0] for row in existing}
    known_ids = {row["doc_id"] for row in existing}
    selected, counts = [], dict.fromkeys(TOPICS, 0)

    def issued(row):
        try:
            return datetime.strptime(row["field_issue_datetime"], "%m/%d/%Y")
        except (KeyError, ValueError):
            return datetime.min

    # Publisher 'Final' is a selection preference, never an eligibility decision.
    rows = sorted(rows, key=lambda row: (row.get("field_final_guidance_1") == "Final", issued(row)), reverse=True)
    for row in rows:
        title = html.unescape(re.sub(r"<[^>]+>", "", row.get("title", ""))).strip()
        if re.search(r"veterinary|animal|food safety|tobacco|cosmetic|\bCVM\b", title, re.I):
            continue
        topics = [topic for topic, pattern in TOPICS.items() if re.search(pattern, title, re.I)]
        if not topics or all(counts[topic] >= per_topic for topic in topics):
            continue
        media = links(row.get("field_associated_media_2", ""))
        pages = links(row.get("title", ""))
        pdfs = [urljoin(FEED, url) for url in media if re.search(r"/media/\d+/download(?:$|[?#])", url)]
        if not pdfs or not pages:
            continue
        url = allowed_url(pdfs[0].split("#")[0])
        doc_id = "fda_guidance_" + re.search(r"/media/(\d+)/", url)[1]
        if url in known_urls or doc_id in known_ids:
            continue
        reported = "publisher_" + row.get("field_final_guidance_1", "unconfirmed").lower()
        selected.append({
            "doc_id": doc_id, "title": title, "authority": "FDA", "jurisdiction": "United States",
            "url": url, "source_page": allowed_url(urljoin(FEED, pages[0])),
            "topics": ";".join(topics), "document_type": "draft_guidance" if "draft" in reported else "guidance",
            "reported_status": reported, "review_priority": "high" if "ai_ml" in topics else "normal",
        })
        known_urls.add(url)
        known_ids.add(doc_id)
        for topic in topics:
            counts[topic] += 1
    return selected


def main():
    path = ROOT / "catalog.json"
    original = path.read_bytes()
    catalog = json.loads(original)
    with httpx.Client(timeout=40, headers={"User-Agent": AGENT}) as client:
        raw, _ = bounded_get(client, "https://www.fda.gov/robots.txt", limit=1024 * 1024)
        policy = RobotFileParser()
        policy.parse(raw.decode().splitlines())
        if not policy.can_fetch(AGENT, FEED):
            raise ValueError("Publisher robots policy disallows catalog acquisition")
        raw, _ = bounded_get(client, FEED)
    candidates = select_candidates(json.loads(raw), catalog)
    if path.read_bytes() != original:
        raise RuntimeError("Catalog changed during discovery; refusing overwrite")
    path.write_text(json.dumps(catalog + candidates, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Added {len(candidates)} title-selected candidates; full expert review remains required.")


if __name__ == "__main__":
    main()
