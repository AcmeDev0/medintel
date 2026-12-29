"""Freeze a regional discovery supplement separately from the pilot and 2026 update."""

import json

from scripts import lab_extend as acquisition
from scripts import lab_supplement as build
from scripts.lab_extend import BASE, c, e

FROZEN = BASE / "corpus/phase11.jsonl"
ROOT = BASE / "data/lab-regional"


def main():
    c.OFF_TOPIC.update({"PMC13238708", "PMC13794825", "PMC13433293"})
    original = acquisition.manifest
    extra = list(map(json.loads, acquisition.FROZEN.read_text(encoding="utf8").splitlines()))
    acquisition.manifest = lambda: {**original(), **{r["id"]: r for r in extra}}
    acquisition.ROOT = build.ROOT = ROOT
    acquisition.FROZEN = build.FROZEN = FROZEN
    e.QUERIES = {
        "imaging": '(TITLE:radiograph* OR TITLE:mammography OR TITLE:ultrasound OR TITLE:"medical imaging" OR TITLE:"chest x-ray" OR TITLE:"magnetic resonance imaging") AND (TITLE_ABS:diagnos* OR TITLE_ABS:screening)',
        "devices": '(TITLE:"pulse oximetry" OR TITLE:"pulse oximeter" OR TITLE:wearable* OR TITLE:prosthe* OR TITLE:"point-of-care" OR TITLE:"blood pressure monitor") AND (TITLE_ABS:device* OR TITLE_ABS:monitor* OR TITLE_ABS:equipment OR TITLE_ABS:sensor*)',
    }
    c.FILTER = c.FILTER.replace("2025-12-31", "2026-11-30")
    acquisition.main()
    build.main()


if __name__ == "__main__":
    main()
