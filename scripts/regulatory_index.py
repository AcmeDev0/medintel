"""Fit a sparse page retrieval model. Publish only term weights and page numbers."""

import csv
import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path

import httpx
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
EXTRA = {
    "device-gh": [
        "https://fdaghana.gov.gh/wp-content/uploads/2024/02/GUIDELINES-FOR-THE-REGISTRATION-OF-MEDICAL-DEVICES.pdf",
        "68b4097ea595dc7b63526d9c7709a4466fe84c6b3d930dd11dc5a34021a45d1a",
    ],
    "device-za": [
        "https://www.sahpra.org.za/wp-content/uploads/2023/02/SAHPGL-MD-07_v4-Guideline-on-Questions-and-Answers-Licensing-of-Medical-Device-Establishments.pdf",
        "4b3cdfc63c440227450bf6c6680418b7776b47331c7af7f98664dfa18c8882f8",
    ],
}
STOP = set(
    """this that which their have will with from shall should there these those where what when each would under through only page other and for the including include products product device devices medical nafdac guidelines agency document number date nigeria national also control more than been such into following food drug related including used scope applicable provided details section information list where within required they must whether during relevant requirements reference about either same using effective version specific terms your forms form means part name application listed regulatory authority example document documentation submit regulation regulations submitted""".split()
)


def main():
    register = {
        r["doc_id"]: r for r in json.loads((ROOT / "beta/register.json").read_text(encoding="utf8"))
    }
    pages = []
    counts = Counter()
    corpus = []
    with (ROOT / "corpus/manifest.csv").open(encoding="utf8") as stream:
        for row in csv.DictReader(stream):
            key = row["doc_id"]
            rec = register[key]
            if rec["jurisdiction"] == "Nigeria" and rec["flag"] == "Unverified":
                corpus.append((key, ROOT / "corpus" / row["local_path"], rec["sha256"]))
    for key, (url, digest) in EXTRA.items():
        path = ROOT / "data/regulatory-sources" / (key + ".pdf")
        if not path.exists():
            path.parent.mkdir(exist_ok=True, parents=True)
            response = httpx.get(url, follow_redirects=True, timeout=30)
            response.raise_for_status()
            if hashlib.sha256(response.content).hexdigest() != digest:
                raise ValueError("Source changed: " + key)
            path.write_bytes(response.content)
        corpus.append((key, path, digest))
    for key, path, digest in corpus:
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("Source changed: " + key)
        for n, page in enumerate(PdfReader(path).pages, 1):
            tokens = re.findall(r"\b[a-z]{4,24}\b", page.extract_text().lower())
            freq = Counter(t for t in tokens if t not in STOP)
            if len(freq) < 15:
                continue
            pages.append((key, n, freq))
            counts.update(freq.keys())
    rows = []
    for key, n, freq in pages:
        scores = {
            t: (1 + math.log(f)) * math.log((len(pages) + 1) / (counts[t] + 1))
            for t, f in freq.items()
            if counts[t] >= 2
        }
        top = Counter(scores).most_common(26)
        rows.append([key, n, {t: round(v, 2) for t, v in top}])
    print(len({r[0] for r in rows}), "documents,", len(rows), "searchable pages")
    (ROOT / "beta/guidance.json").write_text(
        json.dumps(rows, separators=(",", ":")) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main()
