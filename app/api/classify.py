"""
MedIntel AI — Device Classification API Routes.
Prototype medical device classification helper.
"""

import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.config import settings
from app.security import rate_limit
from app.services.rag_engine import rag_engine

logger = logging.getLogger(__name__)
router = APIRouter()


class ClassifyRequest(BaseModel):
    """Device classification request."""

    description: str = Field(
        ...,
        min_length=10,
        max_length=3000,
        description="Detailed description of the medical device",
    )


class ClassifyResponse(BaseModel):
    """Device classification response."""

    classification: str
    sources: list
    device_description: str
    abstained: bool = True
    reason: str = "classification_rules_unavailable"


@router.post(
    "/classify",
    response_model=ClassifyResponse,
    dependencies=[Depends(rate_limit("classify", lambda: settings.RATE_LIMIT_CLASSIFY_PER_MINUTE))],
)
async def classify_device(request: ClassifyRequest):
    """
    Provide a preliminary risk classification discussion based on retrieved context.
    """
    try:
        result = await rag_engine.classify_device(request.description)
        return ClassifyResponse(**result)
    except Exception:
        logger.exception("Error classifying device")
        raise HTTPException(
            status_code=500,
            detail="Unable to classify device right now. Please try again later.",
        ) from None
