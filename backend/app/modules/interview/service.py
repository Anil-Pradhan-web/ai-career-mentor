"""
Interview domain service & business logic.

Coordinates mock interview history queries, session details retrieval,
deletion operations, and WebSocket streaming delegation.
"""
from typing import Any, Dict, Optional
from fastapi import HTTPException, WebSocket
from sqlalchemy.orm import Session

from app.models.models import InterviewSession
from app.core.interview.session import extract_session_meta, visible_chat_history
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

    items = []
    for i in interviews:
        meta = extract_session_meta(i.chat_history)
        items.append({
            "id": i.id,
            "target_role": i.target_role,
            "company_name": meta.get("company"),
            "mode": meta.get("mode"),
            "role_level": meta.get("role_level"),
            "created_at": i.created_at.isoformat() if hasattr(i.created_at, "isoformat") else str(i.created_at),
            "score": i.score,
            "status": i.status,
        })

    return {"history": items}


def get_interview_details(db: Session, session_id: str, user_id: Any) -> Dict[str, Any]:
    """Fetch full details of a specific interview session including visible chat history."""
    uid = getattr(user_id, "id", user_id)
    session = (
        db.query(InterviewSession)
        .filter(InterviewSession.id == session_id, InterviewSession.user_id == uid)
        .first()
    )

    if not session:
        raise HTTPException(status_code=404, detail="Interview not found")

    meta = extract_session_meta(session.chat_history)
    visible = visible_chat_history(session.chat_history)
    scorecard = next(
        (m.get("scorecard") for m in reversed(visible) if m.get("type") == "feedback" and m.get("scorecard")),
        None,
    )

    return {
        "id": session.id,
        "target_role": session.target_role,
        "role": session.target_role,
        "company_name": meta.get("company"),
        "mode": meta.get("mode"),
        "role_level": meta.get("role_level"),
        "score": session.score,
        "status": session.status,
        "created_at": session.created_at.isoformat() if hasattr(session.created_at, "isoformat") else str(session.created_at),
        "chat_history": visible,
        "scorecard": scorecard,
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
    provider: str = "groq",
    tts_enabled: bool = True,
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
        provider=provider,
        tts_enabled=tts_enabled,
    )


__all__ = [
    "get_interview_history",
    "get_interview_details",
    "delete_interview",
    "handle_websocket_connection",
]
