"""Run labelled cases through Ask and retain answers for independent review."""
import argparse
import hashlib
import json
import time
from pathlib import Path

from pydantic import Field, TypeAdapter

from app.config import settings
from app.corpus import registry
from app.services.rag_engine import SYSTEM_PROMPT, rag_engine
from app.workbench import InputModel, now


class Case(InputModel):
    id: str = Field(min_length=1)
    question: str = Field(min_length=3)
    jurisdiction: str | None = None
    topic: str | None = None
    expect_abstention: bool
    expected_documents: list[str]
    reviewer: str = Field(min_length=2)


def evaluate(raw: bytes, query):
    cases = TypeAdapter(list[Case]).validate_json(raw)
    if not cases or len({case.id for case in cases}) != len(cases):
        raise ValueError("Provide a nonempty case set with unique IDs")
    if any(c.expect_abstention == bool(c.expected_documents) for c in cases):
        raise ValueError("List expected document IDs exactly for answerable cases")
    _, revision = registry()
    rows = []
    for case in cases:
        start = time.monotonic()
        result = query(case.question, case.jurisdiction, case.topic)
        if registry()[1] != revision:
            raise ValueError("Manifest changed during evaluation")
        cited = {s["doc_id"] for s in result["sources"]}
        rows.append({"case": case.model_dump(), "result": result,
                     "seconds": round(time.monotonic() - start, 3),
                     "missing_documents": sorted(set(case.expected_documents) - cited),
                     "unexpected_documents": sorted(cited - set(case.expected_documents)),
                     "claim_support_review": "pending"})
    answerable = sum(not c.expect_abstention for c in cases)
    return {"at": now(), "model": settings.GEMINI_MODEL, "manifest": revision,
            "cases_sha256": hashlib.sha256(raw).hexdigest(),
            "prompt_sha256": hashlib.sha256(SYSTEM_PROMPT.encode()).hexdigest(),
            "answerable": answerable, "unanswerable": len(cases) - answerable,
            "false_abstentions": sum(not r["case"]["expect_abstention"] and
                                     r["result"]["abstained"] for r in rows),
            "unexpected_answers": sum(r["case"]["expect_abstention"] and
                                      not r["result"]["abstained"] for r in rows),
            "runs": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new report path")
    report = evaluate(args.cases.read_bytes(), rag_engine._query_sync)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
