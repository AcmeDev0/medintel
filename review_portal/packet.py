"""Check and prepare the five open-licence evaluation sources locally."""
import hashlib
import json
from pathlib import Path

from app.services import catalogue, pilot


def main():
    destination = Path("data/reviewer-invitations")
    packet, rows, data, pool = pilot.load()
    index = catalogue.Catalogue()
    with index.connection() as db:
        index.begin(db)
        for claim, (key, number, digest) in data["claims"]:
            if key not in data["nigeria"]:
                raise ValueError("Unexpected source")
            catalogue.verified_xml(rows, key)
            doc = db.execute("SELECT * FROM papers WHERE id=?", (key,)).fetchone()
            meta = json.loads(doc["metadata"])
            passages = [{"chunk": r["ordinal"], "section": meta["sections"][r["page"] - 1], "text": r["body"]}
                        for r in db.execute("SELECT * FROM passages WHERE paper=? ORDER BY ordinal", (key,))]
            if hashlib.sha256(passages[number-1]["text"].encode()).hexdigest() != digest:
                raise ValueError("Changed citation")
            result = {"id": key, "packet": packet, "title": meta["title"], "url": meta["url"],
                      "doi": meta["doi"], "rights": meta["rights"], "claim": claim,
                      "anchor": number, "passages": passages}
            (destination / (key + ".json")).write_text(json.dumps(result), encoding="utf8")


if __name__ == "__main__":
    main()
