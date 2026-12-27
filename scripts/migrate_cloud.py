"""Create the application schema and optionally copy a stopped SQLite workbench."""
import argparse
import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from psycopg import sql

from app.config import settings
from app.postgres import database, migrate

TABLES = {
    "projects": "id payload created_at",
    "accounts": "username digest role",
    "members": "project_id username access",
    "items": "id project_id payload version",
    "evidence": "id project_id payload",
    "events": "sequence project_id payload",
    "pilot_reviews": "project_id packet case_id actor position_no payload",
    "source_reviews": "seq doc_id fingerprint payload",
}


def transfer(path):
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as src, database() as dest:
        src.execute("BEGIN")
        version = src.execute("PRAGMA user_version").fetchone()[0]
        if version not in (2, 3):
            raise ValueError("Expected schema v2 or v3")
        for table, columns in TABLES.items():
            if version == 2 and table == "pilot_reviews":
                continue
            name = sql.Identifier(table)
            if dest.conn.execute(sql.SQL("SELECT 1 FROM {} LIMIT 1").format(name)).fetchone():
                raise ValueError("Destination must be empty")
            fields = columns.split()
            with dest.conn.cursor().copy(sql.SQL("COPY {} ({}) FROM STDIN").format(
                    name, sql.SQL(",").join(map(sql.Identifier, fields)))) as writer:
                for row in src.execute("SELECT * FROM " + table + " ORDER BY rowid"):  # noqa: S608
                    if len(row) != len(fields):
                        raise ValueError("Unexpected table layout")
                    writer.write_row(row)
        for table, key in (("events", "sequence"), ("source_reviews", "seq")):
            dest.conn.execute(sql.SQL("SELECT setval(pg_get_serial_sequence(%s,%s),COALESCE(MAX({}),0)+1,false) FROM {}")
                              .format(sql.Identifier(key), sql.Identifier(table)), (table, key))


def transfer_indexes(directory):
    from app.services.cloud_index import CloudIndex
    from app.services.research_index import MiniLM

    if not directory.is_dir():
        raise ValueError("Index directory unavailable")
    with database() as db:
        projects = [row[0] for row in db.execute("SELECT id FROM projects")]
    for project_id in projects:
        source = directory / (hashlib.sha256(project_id.encode()).hexdigest() + ".sqlite3")
        if not source.exists():
            continue
        index = CloudIndex(project_id, MiniLM)
        with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as src, index.connection() as dest:
            src.execute("BEGIN")
            if src.execute("SELECT model FROM config").fetchone() != (MiniLM.name,):
                raise ValueError("Incompatible embeddings")
            for paper, digest, meta, count in src.execute("SELECT * FROM papers ORDER BY rowid"):
                old = dest.execute("SELECT digest FROM papers WHERE id=?", (paper,)).fetchone()
                if old and old[0] == digest:
                    continue
                if old:
                    raise ValueError("Destination version conflict")
                dest.execute("INSERT INTO papers VALUES (?,?,?,?)", (paper, digest, meta, count))
                passages = src.execute("SELECT page,ordinal,body,vector FROM passages WHERE paper=?", (paper,))
                copied = 0
                for page, ordinal, text, vector in passages:
                    if len(vector) != 384 * 4:
                        raise ValueError("Unexpected embedding dimensions")
                    index.insert_passage(dest, paper, page, ordinal, text, vector, json.loads(meta)["title"])
                    copied += 1
                if copied != count:
                    raise ValueError("Incomplete source index")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--from-sqlite", type=Path)
    parser.add_argument("--index-dir", type=Path)
    args = parser.parse_args()
    settings.check_runtime()
    if settings.QUEUE_IMPORTS:
        from app.imports import ensure_private_bucket
        ensure_private_bucket()
    migrate()
    if args.from_sqlite:
        transfer(args.from_sqlite)
    if args.index_dir:
        transfer_indexes(args.index_dir)
    print("Workbench schema ready.")
