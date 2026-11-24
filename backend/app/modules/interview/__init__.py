"""
Interview vertical slice module.
"""
from app.modules.interview.router import router
from app.modules.interview.models import InterviewSession
from app.modules.interview.schemas import (
    InterviewHistoryItem,
    InterviewHistoryResponse,
    InterviewDetailResponse,
    InterviewDeleteResponse,
    CandidateProfile,
    AnswerEvaluation,
    PhaseScore,
    FeedbackReport,
)
from app.modules.interview.service import (
    get_interview_history,
    get_interview_details,
    delete_interview,
    handle_websocket_connection,
)

__all__ = [
    "router",
    "InterviewSession",
    "InterviewHistoryItem",
    "InterviewHistoryResponse",
    "InterviewDetailResponse",
    "InterviewDeleteResponse",
    "CandidateProfile",
    "AnswerEvaluation",
    "PhaseScore",
    "FeedbackReport",
    "get_interview_history",
    "get_interview_details",
    "delete_interview",
    "handle_websocket_connection",
]
