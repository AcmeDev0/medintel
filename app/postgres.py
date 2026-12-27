"""Private Postgres schemas for MedIntel. SQL parameters always travel separately."""
import hashlib
from contextlib import contextmanager

import psycopg
from psycopg import sql

from app.config import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (id text PRIMARY KEY,payload text NOT NULL,created_at text NOT NULL);
CREATE TABLE IF NOT EXISTS accounts (username text PRIMARY KEY,digest text UNIQUE,role text NOT NULL);
CREATE TABLE IF NOT EXISTS members (project_id text REFERENCES projects(id),username text NOT NULL,
    access text NOT NULL,PRIMARY KEY(project_id,username));
CREATE TABLE IF NOT EXISTS evidence (id text PRIMARY KEY,project_id text NOT NULL REFERENCES projects(id),
    payload text NOT NULL,rowid bigserial);
CREATE TABLE IF NOT EXISTS items (id text PRIMARY KEY,project_id text NOT NULL REFERENCES projects(id),
    payload text NOT NULL,version integer NOT NULL,rowid bigserial);
CREATE TABLE IF NOT EXISTS events (sequence bigserial PRIMARY KEY,project_id text NOT NULL REFERENCES projects(id),
    payload text NOT NULL);
CREATE TABLE IF NOT EXISTS source_reviews (seq bigserial PRIMARY KEY,doc_id text NOT NULL,
    fingerprint text NOT NULL,payload text NOT NULL);
CREATE TABLE IF NOT EXISTS pilot_reviews (
                project_id TEXT NOT NULL REFERENCES projects(id), packet TEXT NOT NULL,
                case_id TEXT NOT NULL, actor TEXT NOT NULL, position_no INTEGER NOT NULL,
                payload TEXT NOT NULL, PRIMARY KEY(project_id,packet,case_id,actor));
CREATE INDEX IF NOT EXISTS evidence_project ON evidence(project_id);
CREATE INDEX IF NOT EXISTS items_project ON items(project_id);
CREATE INDEX IF NOT EXISTS events_project ON events(project_id,sequence);
CREATE INDEX IF NOT EXISTS review_document ON source_reviews(doc_id,seq);
CREATE TABLE IF NOT EXISTS imports (id text PRIMARY KEY, project_id text REFERENCES projects(id),
    owner_name text NOT NULL, payload text NOT NULL, status text NOT NULL, created_at timestamptz DEFAULT now(),
    result text, attempts integer DEFAULT 0, lease timestamptz);
"""


def rows(cursor):
    if not cursor.description:
        return tuple
    names = [col.name for col in cursor.description]

    class Row(tuple):
        def keys(self):
            return names

        def __getitem__(self, key):
            return super().__getitem__(names.index(key) if isinstance(key, str) else key)

    return Row


class Session:
    def __init__(self, conn):
        self.conn = conn

    def execute(self, statement, values=()):
        # Only application-owned SQL templates use these two JSON paths.
        query = statement.replace("?", "%s").replace(
            "json_extract(payload,'$.action')", "(payload::jsonb->>'action')").replace(
            "json_extract(payload,'$.after.item_id')", "(payload::jsonb->'after'->>'item_id')")
        return self.conn.execute(query, values)


def connect():
    if not settings.DATABASE_URL:
        raise RuntimeError("DATABASE_URL is required")
    return psycopg.connect(settings.DATABASE_URL, connect_timeout=10, prepare_threshold=None, row_factory=rows)


def migrate():
    with connect() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(196541)")
        conn.execute("CREATE SCHEMA IF NOT EXISTS medintel")
        conn.execute("REVOKE ALL ON SCHEMA medintel FROM PUBLIC")
        conn.execute("SET LOCAL search_path = medintel")
        conn.execute(SCHEMA)


@contextmanager
def database(*, independent=False):
    with connect() as conn:
        conn.execute("SET LOCAL search_path = medintel")
        conn.execute("SET LOCAL lock_timeout = '10s'")
        if not independent:
            # Preserve SQLite BEGIN IMMEDIATE semantics for read-check-write workflows.
            conn.execute("SELECT pg_advisory_xact_lock(196541)")
        yield Session(conn)


def project_schema(project_id):
    return "mi_" + hashlib.sha256(project_id.encode()).hexdigest()[:48]


@contextmanager
def library_connection(project_id, *, initialize=False):
    schema = sql.Identifier(project_schema(project_id))
    with connect() as conn:
        conn.execute("SET LOCAL lock_timeout = '15s'")
        conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 1))", (project_id,))
        if initialize:
            conn.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(schema))
            conn.execute(sql.SQL("REVOKE ALL ON SCHEMA {} FROM PUBLIC").format(schema))
        ext = conn.execute("""SELECT nspname FROM pg_extension e JOIN pg_namespace n
                              ON n.oid=e.extnamespace WHERE extname='vector'""").fetchone()
        if not ext:
            raise RuntimeError("Enable pgvector first")
        conn.execute(sql.SQL("SET LOCAL search_path = {}, {}").format(schema, sql.Identifier(ext[0])))
        yield Session(conn)
