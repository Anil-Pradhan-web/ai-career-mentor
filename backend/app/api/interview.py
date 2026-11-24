"""
Interview API — Backward compatibility shim re-exporting from app.modules.interview.
"""
from app.modules.interview.router import (
    router,
    websocket_endpoint,
    get_interview_history,
    get_interview_details,
    delete_interview,
)
from app.modules.interview.models import InterviewSession
from app.core.interview.websocket_manager import handle_websocket_connection

__all__ = [
    "router",
    "InterviewSession",
    "websocket_endpoint",
    "get_interview_history",
    "get_interview_details",
    "delete_interview",
    "handle_websocket_connection",
]
