"""
Interview slice schemas — request, response, and domain models.
"""
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from app.core.interview.schemas import (
    CandidateProfile,
    AnswerEvaluation,
    PhaseScore,
)
from app.core.interview.feedback import FeedbackReport


class InterviewHistoryItem(BaseModel):
    id: str
    target_role: str
    company_name: Optional[str] = None
    mode: Optional[str] = None
    role_level: Optional[str] = None
    created_at: str
    score: Optional[float] = None
    status: Optional[str] = "completed"


class InterviewHistoryResponse(BaseModel):
    history: List[InterviewHistoryItem] = []


class InterviewDetailResponse(BaseModel):
    id: str
    target_role: str
    role: Optional[str] = None
    company_name: Optional[str] = None
    mode: Optional[str] = None
    role_level: Optional[str] = None
    score: Optional[float] = None
    status: Optional[str] = None
    created_at: str
    chat_history: List[Dict[str, Any]] = []
    scorecard: Optional[Dict[str, Any]] = None


class InterviewDeleteResponse(BaseModel):
    message: str


__all__ = [
    "InterviewHistoryItem",
    "InterviewHistoryResponse",
    "InterviewDetailResponse",
    "InterviewDeleteResponse",
    "CandidateProfile",
    "AnswerEvaluation",
    "PhaseScore",
    "FeedbackReport",
]
