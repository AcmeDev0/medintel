"""Admin-only bulk load for an empty index or an interrupted load of the same corpus."""

import argparse
import hashlib
import json
import os
from pathlib import Path

import psycopg

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--extension", action="store_true")
    parser.add_argument("--regional", action="store_true")
    args = parser.parse_args()
    extension = args.extension or args.regional
    OUT = ROOT / "data" / ("supplement-import" if extension else "lab-import")
    if args.regional:
        OUT = ROOT / "data" / "regional-import"
    hashes = json.loads((OUT / "manifest.json").read_text())
    terms = json.loads((ROOT / "beta/terms.json").read_text(encoding="utf8"))
    if extension:
        terms = {
            r["id"]: r["terms"]
            for r in json.loads(
                (
                    ROOT / ("beta/regional.json" if args.regional else "beta/supplement.json")
                ).read_text(encoding="utf8")
            )
        }
    extension_size = 0
    with psycopg.connect(os.environ["LAB_ADMIN_DSN"], sslmode="verify-full") as db:
        for number, digest in enumerate(hashes, start=1):
            raw = (OUT / f"{number}.json").read_bytes()
            if hashlib.sha256(raw).hexdigest() != digest:
                raise ValueError(f"Invalid batch {number}")
            if number == 1:
                rows = json.loads(raw)
                if set(terms) != {r[0] for r in rows}:
                    raise ValueError("Catalogue mismatch")
                data = json.dumps([r + [terms[r[0]]] for r in rows])
                db.execute(
                    """
                    insert into mi_lab.papers(id,title,rights,digest,domain,year,keywords)
                    select x->>0,x->>1,x->>2,x->>3,x->>4,x->>5,x->>6
                    from jsonb_array_elements(%s::jsonb) x on conflict do nothing
                """,
                    (data,),
                )
            else:
                extension_size += len(json.loads(raw))
                db.execute(
                    """
                    insert into mi_lab.passages(paper,ordinal,section,body,embedding)
                    select x->>0,(x->>1)::smallint,x->>2,x->>3,
                    extensions.l2_normalize((x->>4)::extensions.vector(384))::extensions.halfvec(384)
                    from jsonb_array_elements(%s::jsonb) x on conflict do nothing
                """,
                    (raw.decode(),),
                )
            db.commit()
        counts = db.execute("""
            select count(distinct paper),count(*) from mi_lab.passages
        """).fetchone()
        if counts != (
            (2800, 130128 + extension_size)
            if args.regional
            else (2750, 116508 + extension_size)
            if extension
            else (2500, 116508)
        ):
            raise ValueError(f"Unexpected corpus counts {counts}")
        print(counts)


if __name__ == "__main__":
    main()
