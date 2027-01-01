"""Build a resumable, compact MiniLM supplement without modifying the pilot."""

import base64
import json
import re
import sqlite3
from contextlib import closing

import numpy as np

from app.services.research_index import MiniLM
from scripts.health_fulltext import BASE, ROOT


def select_passage(sections, terms):
    """Pick an intact prose window. Prefer findings with distinctive body terms."""
    best = None
    for ordinal, (label, body) in enumerate(sections, 1):
        for paragraph in body.splitlines():
            if len(paragraph) < 50:
                continue
            sentences = re.split(r"(?<=[.!?])\s+", paragraph)
            for n, sentence in enumerate(sentences):
                if len(sentence) < 45 or len(sentence) > 800:
                    continue
                text = sentence
                for tail in sentences[n + 1 : n + 4]:
                    if len(text) + len(tail) > 650:
                        break
                    text += " " + tail
                if text not in paragraph:
                    continue
                score = sum(w in text.lower() for w in terms) + min(len(text), 450) / 300
                if re.search(r"result|finding|conclusion", label, re.I):
                    score += 2
                if label == "Abstract":
                    score += 1
                if not best or score > best[0]:
                    best = (score, ordinal, label, text)
    if not best:
        raise ValueError("No suitable complete sentence")
    return best[1:]


def encode(vector):
    vector = vector / np.linalg.norm(vector)
    if not np.isfinite(vector).all() or vector.shape != (384,):
        raise ValueError("Invalid vector")
    return base64.b64encode(np.rint(vector * 127).astype(np.int8).tobytes()).decode()


def main():
    terms = json.loads((BASE / "beta/body-terms.json").read_text())
    receipts = {
        r["id"]: r
        for r in map(json.loads, (BASE / "corpus/phase15.jsonl").read_text().splitlines())
    }
    model = MiniLM(BASE / "data/research-model")
    with (
        closing(sqlite3.connect((ROOT / "index.sqlite3").as_uri() + "?mode=ro", uri=True)) as db,
        closing(sqlite3.connect(ROOT / "vectors.sqlite3")) as out,
    ):
        out.execute(
            "create table if not exists vectors(id text primary key,digest text,record text)"
        )
        cached = dict(out.execute("select id,digest from vectors"))
        batch = []

        def flush():
            if not batch:
                return
            vectors = model.encode([row[1][:170] + " " + row[5] for row in batch])
            with out:
                for row, v in zip(batch, vectors, strict=True):
                    key = row[0]
                    out.execute(
                        "insert or replace into vectors values(?,?,?)",
                        (
                            key,
                            receipts[key]["sha256"],
                            json.dumps([*row, encode(v)], ensure_ascii=False),
                        ),
                    )
            batch.clear()

        docs = {
            key: (json.loads(meta), rights)
            for key, meta, rights in db.execute("select id,meta,rights from docs")
        }
        if set(docs) != set(receipts) or len(docs) != 7200:
            raise ValueError("Unexpected snapshot")
        from itertools import groupby

        for i, (key, rows) in enumerate(
            groupby(
                db.execute("select paper,section,body from passages order by rowid"),
                key=lambda r: r[0],
            ),
            1,
        ):
            rec, rights = docs[key]
            if receipts[key]["sha256"] != rec["sha256"]:
                raise ValueError("Receipt mismatch")
            if cached.get(key) == rec["sha256"]:
                continue
            try:
                ordinal, label, text = select_passage(
                    ((label, body) for _, label, body in rows), terms[key][1].split()
                )
            except ValueError as exc:
                raise ValueError(key) from exc
            batch.append(
                [
                    key,
                    rec["title"],
                    rec["year"],
                    ordinal,
                    label,
                    text,
                    rights,
                    rec["domain"],
                    terms[key][1],
                ]
            )
            if len(batch) >= 12:
                flush()
            if i % 300 == 0:
                print(i, flush=True)
        flush()
        output = ROOT / "vectors.json"
        records = [r[0] for r in out.execute("select record from vectors order by id")]
        if len(records) != 7200:
            raise ValueError("Incomplete supplement")
        output.write_text("[" + ",\n".join(records) + "]", encoding="utf8")


if __name__ == "__main__":
    main()
