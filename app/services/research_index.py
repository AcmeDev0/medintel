"""Project-independent, transactional passage retrieval with replaceable embeddings."""
import hashlib
import io
import json
import re
import sqlite3
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from threading import Lock

import numpy as np
from pypdf import PdfReader

MODEL_FILES = {
    "model.onnx": "4f148ba8ae9c2c7fbee4af2b132db8d06c6a6545b47fc83bbb98c3d22b8393e6",
    "tokenizer.json": "da0e79933b9ed51798a3ae27893d3c5fa4a201126cef75586296df9b4d2c62a0",  # SHA-256 checksum, gitleaks:allow
}


class IndexConflict(Exception):
    pass


class MiniLM:
    name = "all-MiniLM-L6-v2:4f148ba8:mean:220-32:v1"

    def __init__(self, directory):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        root = Path(directory) / "onnx"
        for filename, expected in MODEL_FILES.items():
            with (root / filename).open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                    raise ValueError("Unexpected embedding model file")
        self.tokenizer = Tokenizer.from_file(str(root / "tokenizer.json"))
        self.tokenizer.no_truncation()
        self.tokenizer.no_padding()
        self.batch_tokenizer = Tokenizer.from_file(str(root / "tokenizer.json"))
        self.batch_tokenizer.enable_truncation(max_length=256)
        self.batch_tokenizer.enable_padding()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        self.model = ort.InferenceSession(str(root / "model.onnx"), options,
                                          providers=["CPUExecutionProvider"])
        self.lock = Lock()

    def split(self, text):
        # Keep every passage within the encoder window, even for dense technical text.
        offsets = self.tokenizer.encode(text, add_special_tokens=False).offsets
        for start in range(0, len(offsets), 188):
            end = min(len(offsets), start + 220)
            yield text[offsets[start][0]:offsets[end - 1][1]]
            if end == len(offsets):
                break

    def encode(self, texts):
        with self.lock:
            batch = self.batch_tokenizer.encode_batch(texts)
            inputs = {"input_ids": np.array([t.ids for t in batch], dtype=np.int64),
                      "attention_mask": np.array([t.attention_mask for t in batch], dtype=np.int64),
                      "token_type_ids": np.array([t.type_ids for t in batch], dtype=np.int64)}
            hidden = self.model.run(None, {i.name: inputs[i.name] for i in self.model.get_inputs()})[0]
            mask = inputs["attention_mask"][:, :, None].astype(np.float32)
            return (hidden * mask).sum(axis=1) / mask.sum(axis=1)


@lru_cache(maxsize=1)
def encoder(directory):
    return MiniLM(directory)


def pages(raw, suffix):
    if suffix == ".pdf":
        try:
            reader = PdfReader(io.BytesIO(raw))
            if reader.is_encrypted or len(reader.pages) > 500:
                raise ValueError
            for n, page in enumerate(reader.pages, 1):
                yield n, page.extract_text() or ""
        except Exception as exc:
            raise ValueError("Provide a readable, unencrypted PDF with at most 500 pages.") from exc
    elif suffix in {".txt", ".md"}:
        if b"\x00" in raw:
            raise ValueError("Expected UTF-8 text.")
        yield 1, raw.decode("utf-8-sig")
    else:
        raise ValueError("Unsupported format")


def vectors(model, texts):
    matrix = np.asarray(model.encode(texts), dtype="<f4")
    if matrix.ndim != 2 or len(matrix) != len(texts) or not np.isfinite(matrix).all():
        raise ValueError("Invalid embeddings")
    norm = np.linalg.norm(matrix, axis=1, keepdims=True)
    if not np.all(norm > 0):
        raise ValueError("Empty embedding")
    return matrix / norm


class ResearchIndex:
    """One SQLite file per access boundary. Callers authenticate and select the path."""

    def __init__(self, path, model):
        self.path = Path(path)
        self.model = model
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as db:
            db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS config(model TEXT PRIMARY KEY);
                CREATE TABLE IF NOT EXISTS papers(
                    id TEXT PRIMARY KEY, digest TEXT UNIQUE, metadata TEXT, chunks INTEGER);
                CREATE TABLE IF NOT EXISTS passages(
                    id INTEGER PRIMARY KEY, paper TEXT REFERENCES papers(id), page INTEGER,
                    ordinal INTEGER, body TEXT, vector BLOB, UNIQUE(paper,ordinal));
                CREATE VIRTUAL TABLE IF NOT EXISTS terms USING fts5(title, body, tokenize='porter unicode61');
                CREATE TRIGGER IF NOT EXISTS remove_terms AFTER DELETE ON passages BEGIN
                    DELETE FROM terms WHERE rowid=old.id;
                END;
            """)
            self.begin(db, True)
            current = db.execute("SELECT model FROM config").fetchone()
            if not current:
                db.execute("INSERT INTO config VALUES (?)", (model.name,))
            elif current[0] != model.name:
                raise IndexConflict("Embedding version changed. Build a fresh index.")

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def begin(db, write=False):
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")

    def inventory(self):
        with self.connection() as db:
            return [dict(json.loads(r["metadata"]), id=r["id"], sha256=r["digest"], chunks=r["chunks"])
                    for r in db.execute("SELECT * FROM papers ORDER BY rowid DESC")]

    def ingest(self, paper_id, raw, suffix, metadata, previous=None, *, sections=None):
        digest = hashlib.sha256(raw).hexdigest()
        with self.connection() as db:
            existing = db.execute("SELECT * FROM papers WHERE id=? OR digest=?", (paper_id, digest)).fetchall()
            if existing:
                row = existing[0]
                if len(existing) > 1 or row["id"] != paper_id:
                    raise IndexConflict("This file is already registered under another ID.")
                if row["digest"] == digest and json.loads(row["metadata"]) == metadata:
                    return {"id": paper_id, "sha256": digest, "chunks": row["chunks"], "changed": False}
                if not previous or previous != row["digest"]:
                    raise IndexConflict("Already indexed. Supply the existing hash to replace this version.")
            elif previous:
                raise IndexConflict("Original version unavailable.")
        chunks = []
        skipped = []
        size = 0
        for page, text in (sections if sections is not None else pages(raw, suffix)):
            text = " ".join(text.split())
            if not text:
                skipped.append(page)
                continue
            size += len(text)
            if size > 2_000_000:
                raise ValueError("Extracted text exceeds the project import limit.")
            chunks.extend((page, part) for part in self.model.split(text) if part.strip())
            if len(chunks) > 3000:
                raise ValueError("Too many passages in one file.")
        if not chunks:
            raise ValueError("No extractable text. OCR scanned originals before importing.")
        encoded = []
        for start in range(0, len(chunks), 16):
            encoded.extend(v.tobytes() for v in vectors(
                self.model, [body for _, body in chunks[start:start + 16]]))
        # Slow extraction and inference happen outside the write transaction.
        with self.connection() as db:
            self.begin(db, True)
            current = db.execute("SELECT * FROM papers WHERE id=? OR digest=?", (paper_id, digest)).fetchall()
            if current != existing:
                raise IndexConflict("Library changed during import. Refresh before retrying.")
            db.execute("DELETE FROM passages WHERE paper=?", (paper_id,))
            db.execute("DELETE FROM papers WHERE id=?", (paper_id,))
            db.execute("INSERT INTO papers VALUES (?,?,?,?)",
                       (paper_id, digest, json.dumps(metadata), len(chunks)))
            for ordinal, ((page, text), vector) in enumerate(zip(chunks, encoded, strict=True), 1):
                self.insert_passage(db, paper_id, page, ordinal, text, vector, metadata["title"])
        return {"id": paper_id, "sha256": digest, "chunks": len(chunks), "changed": True,
                "skipped_pages": skipped}

    def withdraw(self, paper_id, digest):
        with self.connection() as db:
            self.begin(db, True)
            if not db.execute("SELECT 1 FROM papers WHERE id=? AND digest=?", (paper_id, digest)).fetchone():
                raise IndexConflict("Version unavailable. Refresh the library.")
            db.execute("DELETE FROM passages WHERE paper=?", (paper_id,))
            db.execute("DELETE FROM papers WHERE id=?", (paper_id,))

    def search(self, query, limit=8, *, concepts=None):
        words = re.findall(r"[^\W_]+", query.casefold())
        if not words or not 1 <= limit <= 25:
            raise ValueError("Supply a search phrase and a limit from 1 to 25.")
        stop = {"a", "an", "and", "are", "as", "at", "by", "do", "does", "for", "from", "how",
                "in", "is", "of", "on", "or", "the", "to", "was", "were", "what", "which", "with"}
        keywords = [word for word in words if word not in stop]
        if not keywords:
            return []
        with self.connection() as db:
            self.begin(db)
            if not db.execute("SELECT 1 FROM papers LIMIT 1").fetchone():
                return []
            q = vectors(self.model, [query])[0]
            ranker = concepts(query, keywords) if concepts else None
            lexical, dense = self.candidates(db, ranker.terms if ranker else keywords, q)
            if ranker:
                # Multi-word concepts can disappear in an OR pool dominated by common terms.
                phrases = [p for group in ranker.groups for p in group if " " in p]
                if phrases:
                    extra = self.phrase_candidates(db, phrases)
                    lexical = list(dict.fromkeys([*lexical, *extra]))
            similarity = {i: s for s, i in dense}
            semantic = [i for s, i in dense if s >= 0.30]
            ranks = [{i: n for n, i in enumerate(ids, 1)} for ids in (lexical, semantic)]
            hits = []
            for i in sorted(set(lexical) | set(semantic)):
                row = db.execute("""SELECT p.*, d.metadata,d.digest FROM passages p
                    JOIN papers d ON p.paper=d.id WHERE p.id=?""", (i,)).fetchone()
                meta = json.loads(row["metadata"])
                if "sections" in meta:
                    meta["section"] = meta.pop("sections")[row["page"] - 1]
                tokens = re.findall(r"[^\W_]+", row["body"].casefold())
                coverage = len(set(keywords) & set(tokens)) / len(set(keywords))
                phrase = " " + " ".join(words) + " " in " " + " ".join(tokens) + " "
                cosine = similarity.get(i)
                if cosine is None:
                    cosine = float(np.frombuffer(row["vector"], dtype="<f4") @ q)
                fusion = sum(1 / (60 + rank[i]) for rank in ranks if i in rank)
                score = 12 * fusion + 0.35 * cosine + 0.25 * coverage + 0.2 * phrase
                if ranker:
                    score += ranker.bonus(meta["title"], row["body"])
                hits.append({**meta, "id": row["paper"], "sha256": row["digest"],
                             "page": row["page"], "chunk": row["ordinal"], "text": row["body"],
                             "lexical_rank": ranks[0].get(i), "vector_rank": ranks[1].get(i),
                             "similarity": round(cosine, 5), "score": round(score, 5)})
        if concepts:
            unique = {}
            for hit in sorted(hits, key=lambda h: (-h["score"], h["id"], h["chunk"])):
                unique.setdefault(hit["id"], hit)
            return list(unique.values())[:limit]
        # Penalise repeated papers without starving a one-paper collection.
        selected = []
        counts = {}
        while hits and len(selected) < limit:
            best = max(hits, key=lambda h: h["score"] - 0.09 * counts.get(h["id"], 0))
            hits.remove(best)
            counts[best["id"]] = counts.get(best["id"], 0) + 1
            selected.append(best)
        return selected

    @staticmethod
    def insert_passage(db, paper_id, page, ordinal, text, vector, title):
        row = db.execute("INSERT INTO passages(paper,page,ordinal,body,vector) VALUES(?,?,?,?,?)",
                         (paper_id, page, ordinal, text, vector))
        db.execute("INSERT INTO terms(rowid,title,body) VALUES(?,?,?)",
                   (row.lastrowid, title, text))

    @staticmethod
    def candidates(db, keywords, q, domain=None):
        match = " OR ".join(f'"{w}"' for w in dict.fromkeys(keywords[:64]))
        if domain:
            args = (domain,)
            vector_sql = """SELECT id, vector FROM passages WHERE paper IN (
                SELECT id FROM papers WHERE json_extract(metadata,'$.domain')=?)"""
            # Scan the matching FTS postings once, then filter their papers. Using
            # rowid IN (...) here makes SQLite repeat the MATCH for every passage.
            lexical_sql = """SELECT terms.rowid AS rowid FROM terms
                CROSS JOIN passages AS p ON p.id=terms.rowid
                WHERE terms MATCH ? AND p.paper IN (
                    SELECT id FROM papers WHERE json_extract(metadata,'$.domain')=?)"""
        else:
            args = ()
            vector_sql = "SELECT id, vector FROM passages"
            lexical_sql = "SELECT rowid FROM terms WHERE terms MATCH ?"
        lexical = [r[0] for r in db.execute(
            lexical_sql + " ORDER BY bm25(terms,0.25,1),terms.rowid LIMIT 60", (match, *args))]
        dense = []
        cursor = db.execute(vector_sql, args)
        while batch := cursor.fetchmany(512):
            matrix = np.stack([np.frombuffer(r["vector"], dtype="<f4") for r in batch])
            sims = matrix @ q
            dense.extend((float(s), row["id"]) for s, row in zip(sims, batch, strict=True))
            dense = sorted(dense, reverse=True)[:60]
        return lexical, dense
