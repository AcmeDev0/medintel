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
    "class-za": [
        "https://www.sahpra.org.za/wp-content/uploads/2025/03/SAHPGL-MD-04_v5-Guideline-for-Classification-of-MD-and-IVDs.pdf",
        "639746848fa8da671fc612d62d241cc64add0846f77b9930f8199fb81de62f6e",
    ],
    "device-tz": [
        "https://www.tmda.go.tz/uploads/publications/en-1797585184-COMPENDIUM%20OF%20GUIDELINES%20FOR%20MARKETING%20AUTHORIZATION%20OF%20MEDICAL%20DEVICES%2C.pdf",
        "0df544689c5e4e114a201c7d26da3ba9a110a1e85942910032a68e567e276e89",
    ],
    "medicine-tz": [
        "https://www.tmda.go.tz/uploads/publications/en-1797577578-22_The%20Guidelines%20on%20Regulatory%20Reliance%20for%20Marketing%20Authorisation%20of%20Human%20Medicinal%20Products%20July%2C%202025.pdf",
        "fda8286b3b64c86fea0314d4a5cab046e541c1ae91b01a6370721c938c2777ee",
    ],
    "medicine-gh": [
        "https://fdaghana.gov.gh/wp-content/uploads/2024/09/GUIDELINES-ON-REGISTRATION-OF-ALLOPATHIC-DRUGS.pdf",
        "9905642c0d1e42d2ef83e25feee7c543d4c29be1640e48fa59e427efdee54455",
    ],
    "small-gh": [
        "https://fdaghana.gov.gh/wp-content/uploads/2024/09/GUIDELINES-ON-REGISTRATION-OF-ALLOPATHIC-MEDICINES-CONSIDERED-FOR-SMALL-SCALE-MANUFACTURE-I.pdf",
        "f9b5fe60ee77e7c1008fd858fbebb653ef8315bb848d494851bc9cf5eeca5de3",
    ],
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
