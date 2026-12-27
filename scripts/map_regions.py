"""Rebuild country/region evidence from the pinned XML without network access."""
import json

from app.services import catalogue, pmc, regions


def main():
    rows = catalogue.manifest()
    records = {}
    for key in rows:
        raw = catalogue.verified_xml(rows, key)
        records[key] = regions.signals(*pmc.parse(raw, key))
        if len(records) % 500 == 0:
            print(len(records), flush=True)
    root = catalogue.ROOT
    pending = root / "regions.tmp"
    pending.write_text(json.dumps({"snapshot": catalogue.snapshot_id(rows), "records": records}),
                       encoding="utf8")
    pending.replace(root / "regions.json")
    for methods in (False, True):
        report = regions.summarize(rows, records, rows, methods=methods)
        report.pop("records")
        print(methods, report["matched"], report["countries"]["Nigeria"], flush=True)
        suffix = "methods" if methods else "all"
        (catalogue.BASE_DIR / "docs" / f"africa-{suffix}.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
