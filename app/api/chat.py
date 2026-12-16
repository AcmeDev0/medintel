"""
MedIntel AI — Chat API Routes.
Handles regulatory Q&A chat interactions.
"""

import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.config import settings
from app.security import rate_limit
from app.services.rag_engine import rag_engine

logger = logging.getLogger(__name__)
router = APIRouter()


class ChatRequest(BaseModel):
    """Chat request model."""

    message: str = Field(..., min_length=3, max_length=2000, description="The regulatory question")
    jurisdiction: str | None = Field(default=None, min_length=2, max_length=120)
    topic: str | None = Field(default=None, min_length=2, max_length=80, pattern=r"^[a-z0-9_]+$")


class ChatResponse(BaseModel):
    """Chat response model with sources."""

    answer: str
    sources: list
    query: str
    abstained: bool = False
    reason: str = "generated_answer_requires_review"
    claims: list = Field(default_factory=list)
    citation_check: str = "not_performed"


@router.post(
    "/chat",
    response_model=ChatResponse,
    dependencies=[Depends(rate_limit("chat", lambda: settings.RATE_LIMIT_CHAT_PER_MINUTE))],
)
async def chat(request: ChatRequest):
    """
    Send a regulatory question and get a response grounded in retrieved documents.
    """
    try:
        # These are exact source filters, not an AI guess at legal applicability.
        result = await rag_engine.query(request.message, jurisdiction=request.jurisdiction, topic=request.topic)
        return ChatResponse(**result)
    except Exception:
        logger.exception("Error processing chat query")
        raise HTTPException(
            status_code=500,
            detail="Unable to process your question right now. Please try again later.",
        ) from None


@router.get("/chat/stats")
async def chat_stats():
    """Get knowledge base statistics."""
    return rag_engine.get_collection_stats()
