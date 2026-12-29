"""Build public reading pairs from existing MiniLM passage vectors. Export IDs only."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def main():
    papers = {}
    for folder in ("africa-library", "lab-extension", "lab-regional"):
        path = ROOT / "data" / folder / "index.sqlite3"
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
            for key, blob in db.execute("select paper,vector from passages order by id"):
                v = np.frombuffer(blob, dtype="<f4")
                if v.shape != (384,) or not np.isfinite(v).all():
                    raise ValueError(key)
                papers.setdefault(key, np.zeros(384))[:] += v
    if len(papers) != 2800:
        raise ValueError("Unexpected index size")
    keys = sorted(papers)
    matrix = np.stack([papers[k] for k in keys])
    matrix /= np.linalg.norm(matrix, axis=1, keepdims=True)
    similarity = matrix @ matrix.T
    if not np.isfinite(similarity).all():
        raise ValueError("Invalid vector")
    np.fill_diagonal(similarity, -1)
    pairs = {key: [keys[j] for j in np.argsort(-similarity[i])[:3]] for i, key in enumerate(keys)}
    (ROOT / "beta/pairs.json").write_text(json.dumps(pairs, sort_keys=True) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
