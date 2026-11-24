"""
LinkedIn vertical slice Pydantic schemas and validation models.
"""
from typing import Any, Dict, Optional
from pydantic import BaseModel

from app.models.validation import LinkedInStrategyModel
from app.models.schemas import LinkedInStrategyResponse


class LinkedInOptimizeRequest(BaseModel):
    target_role: str
    provider: Optional[str] = None


class LinkedInOptimizeResponse(BaseModel):
    strategy: Dict[str, Any]
    cached: bool


__all__ = [
    "LinkedInOptimizeRequest",
    "LinkedInOptimizeResponse",
    "LinkedInStrategyModel",
    "LinkedInStrategyResponse",
]

