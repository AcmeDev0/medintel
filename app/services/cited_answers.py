"""Validate model-generated references against retrieved text before display.

Quote matching establishes citation existence, not semantic entailment.
"""

import json
import re

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from app.source_verification import normalize


class Citation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_id: int = Field(ge=1, strict=True)
    quote: str = Field(min_length=20, max_length=500)

    @field_validator("quote")
    @classmethod
    def short_quote(cls, value):
        if len(re.findall(r"\b\w+\b", normalize(value))) < 5:
            raise ValueError("Select a substantive sentence of at least five words")
        if len(value.split()) > 25:
            raise ValueError("Quote exceeds 25 words")
        return value


class Claim(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=5, max_length=1200)
    citations: list[Citation] = Field(min_length=1, max_length=3)


class AnswerDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    abstain: bool = Field(strict=True)
    claims: list[Claim] = Field(default_factory=list, max_length=6)


def validate_draft(raw: str, documents) -> AnswerDraft | None:
    # This boundary treats model output as untrusted input, just like an HTTP
    # request. A syntactically valid answer still needs real source excerpts.
    # Quote existence is not semantic entailment: expert evaluation is separate.
    try:
        draft = AnswerDraft.model_validate(json.loads(raw))
        if draft.abstain or not draft.claims:
            return None
        quoted = {}
        for claim in draft.claims:
            for citation in claim.citations:
                if citation.source_id > len(documents):
                    return None
                document = documents[citation.source_id - 1]
                passage = normalize(document.page_content)
                quote = normalize(citation.quote)
                # Restrict display to complete extracts. A real substring could
                # omit an earlier negation or be paired with an invented claim.
                if normalize(claim.text) != quote:
                    return None
                if quote not in re.split(r"(?<=[.!?])\s+", passage):
                    return None
                identity = document.metadata.get("doc_id") or document.metadata.get("source") or citation.source_id
                quoted.setdefault(identity, set()).add(quote)
        # Keep excerpts from one document short across claims and retrieved chunks.
        if any(sum(len(quote.split()) for quote in quotes) > 25 for quotes in quoted.values()):
            return None
        return draft
    except (ValueError, TypeError, ValidationError):
        return None
