"""Read-only access to the frozen research sample, isolated from project uploads."""
import hashlib
import json
import re
import sqlite3
from collections import Counter
from contextlib import closing, contextmanager

from app.config import BASE_DIR, settings
from app.services import pmc
from app.services.medical_terms import Concepts
from app.services.research_index import ResearchIndex, encoder

ROOT = BASE_DIR / "data" / "africa-library"
MANIFEST = BASE_DIR / "corpus" / "phase8.jsonl"
LABELS = {
    "neonatal": "Neonatal care and phototherapy",
    "imaging": "Medical imaging and diagnostic AI",
    "devices": "Biomedical device development",
    "digital": "Digital health and health informatics",
    "maternal": "Maternal and child health",
}
TARGET = 500


def phase8():
    return [json.loads(line) for line in MANIFEST.read_text(encoding="utf8").splitlines()]


def manifest():
    path = MANIFEST.with_name("phase9.jsonl")
    rows = phase8() + [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]
    if (Counter(r["domain"] for r in rows) != dict.fromkeys(LABELS, TARGET)
            or len({r["id"] for r in rows}) != len(rows)
            or len({r["doi"] for r in rows}) != len(rows)
            or len({r["pmid"] for r in rows}) != len(rows)
            or len({r["sha256"] for r in rows}) != len(rows)
            or any(not re.fullmatch(r"PMC[1-9][0-9]{0,11}", r["id"]) for r in rows)):
        raise ValueError("Invalid research manifest")
    return {row["id"]: row for row in rows}


def snapshot_id(rows):
    return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()


def checked_manifest():
    rows = manifest()
    status = json.loads((ROOT / "status.json").read_text(encoding="utf8"))
    if not isinstance(status, dict) or status.get("snapshot") != snapshot_id(rows):
        raise ValueError("Check PMC status before use")
    return rows


def source(key):
    return verified_xml(checked_manifest(), key)


def verified_xml(rows, key):
    row = rows.get(key)
    if not row:
        raise ValueError("Unknown paper")
    raw = (ROOT / (key + ".xml")).read_bytes()
    if hashlib.sha256(raw).hexdigest() != row["sha256"]:
        raise ValueError("Paper changed")
    return raw


class Catalogue(ResearchIndex):
    def __init__(self, domain=None):
        if domain and domain not in LABELS:
            raise ValueError("Unknown domain")
        self.domain = domain
        self.path = ROOT / "index.sqlite3"
        try:
            self.model = encoder(settings.RESEARCH_MODEL_DIR)
        except Exception as exc:
            raise ValueError("Research model unavailable") from exc

    @contextmanager
    def connection(self):
        uri = self.path.as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as db:
            db.row_factory = sqlite3.Row
            with db:
                yield db

    def search(self, query, limit=8, *, enhanced=True):
        return super().search(query, limit, concepts=Concepts if enhanced else None)

    def phrase_candidates(self, db, phrases):
        match = " OR ".join(f'"{phrase}"' for phrase in phrases[:24])
        return [r[0] for r in db.execute("""SELECT terms.rowid FROM terms
            CROSS JOIN passages p ON p.id=terms.rowid
            WHERE terms MATCH ? AND (?='' OR p.paper IN (
                SELECT id FROM papers WHERE json_extract(metadata,'$.domain')=?))
            ORDER BY bm25(terms,2,1),terms.rowid LIMIT 60""", (match, self.domain or "", self.domain))]

    def candidates(self, db, keywords, q):
        return super().candidates(db, keywords, q, self.domain)

    def begin(self, db, write=False):
        super().begin(db, write)
        config = db.execute("SELECT model FROM config").fetchone()
        if not config or config[0] != self.model.name:
            raise ValueError("Encoder mismatch")
        expected = checked_manifest()
        actual = db.execute("SELECT id,digest,metadata,chunks FROM papers").fetchall()
        if len(actual) != len(expected):
            raise ValueError("Incomplete library")
        for paper in actual:
            if paper["id"] not in expected:
                raise ValueError("Unregistered article")
            record = expected[paper["id"]]
            meta = json.loads(paper["metadata"])
            if (not paper["chunks"] or paper["digest"] != record["sha256"]
                    or any(meta.get(k) != v for k, v in record.items())):
                raise ValueError("Index does not match manifest")

    def matching(self, terms):
        """All unique papers ranked by their best matching passage."""
        query = " AND ".join(f'"{term}"' for term in terms)
        with self.connection() as db:
            self.begin(db)
            if not terms:
                return [r[0] for r in db.execute("SELECT id FROM papers ORDER BY id")], query
            hits = db.execute("""SELECT p.paper FROM terms JOIN passages p ON terms.rowid=p.id
                WHERE terms MATCH ? ORDER BY bm25(terms,0.25,1), p.paper, p.ordinal""", (query,))
            ids = list(dict.fromkeys(hit["paper"] for hit in hits))
        return ids, query

    def screening(self, terms):
        ids, query = self.matching(terms)
        snapshot = checked_manifest()
        rows = []
        for key in ids[:25]:
            row = snapshot[key]
            metadata, sections = pmc.parse(verified_xml(snapshot, key), key)
            abstract = " ".join(text for i, text in sections if metadata["sections"][i - 1] == "Abstract")
            rows.append({**row, "abstract": abstract, "pmcid": key, "authors": metadata["rights"],
                         "kind": "PMC publication", "excluded": False})
        name = "MedIntel full-text sample"
        return {name: rows}, [{"library": name, "total": len(ids), "sample": len(rows),
                               "query": query, "error": ""}]

    def summary(self):
        with self.connection() as db:
            self.begin(db)
            rows = db.execute("""SELECT json_extract(metadata,'$.domain') AS domain,
                count(*) AS papers, sum(chunks) AS passages FROM papers GROUP BY domain""")
            return [{"domain": r["domain"], "name": LABELS[r["domain"]],
                     "papers": r["papers"], "passages": r["passages"]} for r in rows]
