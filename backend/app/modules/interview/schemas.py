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


class InterviewTranscribeResponse(BaseModel):
    text: str
    provider: str
    model: str
    duration_ms: int
    remaining_daily_clips: Optional[int] = None


__all__ = [
    "InterviewHistoryItem",
    "InterviewHistoryResponse",
    "InterviewDetailResponse",
    "InterviewDeleteResponse",
    "InterviewTranscribeResponse",
    "CandidateProfile",
    "AnswerEvaluation",
    "PhaseScore",
    "FeedbackReport",
]
