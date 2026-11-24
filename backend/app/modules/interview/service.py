"""
Interview domain service & business logic.

Coordinates mock interview history queries, session details retrieval,
deletion operations, and WebSocket streaming delegation.
"""
from typing import Any, Dict, Optional
from fastapi import HTTPException, WebSocket
from sqlalchemy.orm import Session

from app.models.models import InterviewSession
from app.core.interview.websocket_manager import handle_websocket_connection as _core_handle_websocket_connection


def get_interview_history(db: Session, user_id: Any) -> Dict[str, Any]:
    """Fetch previous mock interviews for the user ordered by creation date."""
    uid = getattr(user_id, "id", user_id)
    interviews = (
        db.query(InterviewSession)
        .filter(InterviewSession.user_id == uid)
        .order_by(InterviewSession.created_at.desc())
        .all()
    )

    return {
        "history": [
            {
                "id": i.id,
                "target_role": i.target_role,
                "created_at": i.created_at.isoformat() if hasattr(i.created_at, "isoformat") else str(i.created_at),
                "score": i.score,
                "status": i.status,
            }
            for i in interviews
        ]
    }


def get_interview_details(db: Session, session_id: str, user_id: Any) -> Dict[str, Any]:
    """Fetch full details of a specific interview session including chat history."""
    uid = getattr(user_id, "id", user_id)
    session = (
        db.query(InterviewSession)
        .filter(InterviewSession.id == session_id, InterviewSession.user_id == uid)
        .first()
    )

    if not session:
        raise HTTPException(status_code=404, detail="Interview not found")

    return {
        "id": session.id,
        "target_role": session.target_role,
        "score": session.score,
        "status": session.status,
        "created_at": session.created_at.isoformat() if hasattr(session.created_at, "isoformat") else str(session.created_at),
        "chat_history": session.chat_history or [],
    }


def delete_interview(db: Session, session_id: str, user_id: Any) -> Dict[str, str]:
    """Delete a specific interview session."""
    uid = getattr(user_id, "id", user_id)
    session = (
        db.query(InterviewSession)
        .filter(InterviewSession.id == session_id, InterviewSession.user_id == uid)
        .first()
    )

    if not session:
        raise HTTPException(status_code=404, detail="Interview not found")

    db.delete(session)
    db.commit()
    return {"message": "Interview deleted successfully"}


async def handle_websocket_connection(
    websocket: WebSocket,
    session_id: str,
    role: str = "Software Engineer",
    company: str = "A top tech company",
    company_style: Optional[str] = None,
    company_tier: Optional[str] = "other",
    token: Optional[str] = None,
    type: str = "technical",
    provider: str = "groq",
    role_level: str = "fresher",
    mode: str = "full_mock",
    topic_focus: str = "",
    db: Any = None,
):
    """Coordinates/delegates WebSocket connection to core manager."""
    return await _core_handle_websocket_connection(
        websocket=websocket,
        session_id=session_id,
        role=role,
        company=company,
        company_style=company_style,
        company_tier=company_tier,
        token=token,
        type=type,
        provider=provider,
        role_level=role_level,
        mode=mode,
        topic_focus=topic_focus,
        db=db,
    )


__all__ = [
    "get_interview_history",
    "get_interview_details",
    "delete_interview",
    "handle_websocket_connection",
]
