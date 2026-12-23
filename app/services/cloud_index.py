"""PostgreSQL full-text and pgvector retrieval using the same reranker as local projects."""
import numpy as np

from app.postgres import library_connection
from app.services.research_index import IndexConflict, ResearchIndex


class CloudIndex(ResearchIndex):
    def __init__(self, project_id, model):
        self.project_id = project_id
        self.model = model
        with library_connection(project_id, initialize=True) as db:
            db.conn.execute("""
                CREATE TABLE IF NOT EXISTS config(model text PRIMARY KEY);
                CREATE TABLE IF NOT EXISTS papers(id text PRIMARY KEY, digest text UNIQUE,
                    metadata text, chunks integer, rowid bigserial);
                CREATE TABLE IF NOT EXISTS passages(id bigserial PRIMARY KEY, paper text REFERENCES papers(id),
                    page integer, ordinal integer, body text, vector bytea, embedding vector,
                    terms tsvector, UNIQUE(paper,ordinal));
                CREATE INDEX IF NOT EXISTS passage_terms ON passages USING gin(terms);
            """)
            current = db.execute("SELECT model FROM config").fetchone()
            if not current:
                db.execute("INSERT INTO config VALUES (?)", (model.name,))
            elif current[0] != model.name:
                raise IndexConflict("Embedding version changed. Build a fresh index.")

    def connection(self):
        return library_connection(self.project_id)

    @staticmethod
    def begin(db, write=False):
        """library_connection already owns a transaction and project lock."""

    @staticmethod
    def insert_passage(db, paper_id, page, ordinal, text, vector, title):
        embedding = str(np.frombuffer(vector, dtype="<f4").tolist())
        db.execute("""INSERT INTO passages(paper,page,ordinal,body,vector,embedding,terms)
                    VALUES (?,?,?,?,?,?::vector, setweight(to_tsvector('english',?), 'C') ||
                    setweight(to_tsvector('english',?), 'A'))""",
                   (paper_id, page, ordinal, text, vector, embedding, title, text))

    @staticmethod
    def candidates(db, keywords, q):
        match = " OR ".join(dict.fromkeys(keywords[:64]))
        lexical = [r[0] for r in db.execute("""SELECT id FROM passages, websearch_to_tsquery('english', ?) AS query(t)
                  WHERE terms @@ t ORDER BY ts_rank_cd(terms,t) DESC,id LIMIT 60""", (match,))]
        dense = [(r[0], r[1]) for r in db.execute("""SELECT 1 - (embedding <=> ?::vector) AS similarity, id
                 FROM passages ORDER BY similarity DESC,id DESC LIMIT 60""", (str(q.tolist()),))]
        return lexical, dense
