"""
Interview domain service & business logic.

Coordinates mock interview history queries, session details retrieval,
deletion operations, and WebSocket streaming delegation.
"""
from typing import Any, Dict, Optional
from fastapi import HTTPException, WebSocket, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.rate_limit import (
    commit_daily_quota,
    get_usage,
    release_daily_quota,
    reserve_daily_quota,
)
from app.core.voice.stt_engine import (
    AudioTooLargeError,
    InvalidAudioError,
    STTUnavailableError,
    UnsupportedAudioError,
    transcribe_audio_bytes,
)
from app.models.models import InterviewSession
from app.core.interview.session import extract_session_meta, visible_chat_history
from app.core.interview.websocket_manager import handle_websocket_connection as _core_handle_websocket_connection

DAILY_STT_CLIP_LIMIT = 60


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


async def transcribe_interview_audio(
    audio_bytes: bytes,
    filename: Optional[str],
    content_type: Optional[str],
    user_id: Any,
    role: Optional[str] = None,
    company: Optional[str] = None,
) -> Dict[str, Any]:
    """Validate daily STT budget, transcribe voice clip in-memory, and meter only spoken clips."""
    uid = str(getattr(user_id, "id", user_id))
    used_today = 0 if settings.DEBUG else get_usage(uid, "interview_stt")
    limit_detail = (
        f"Daily voice dictation limit reached ({DAILY_STT_CLIP_LIMIT} clips/day). "
        "Please type your answer or use browser live dictation."
    )
    if not settings.DEBUG and used_today >= DAILY_STT_CLIP_LIMIT:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=limit_detail,
        )
    reservation = reserve_daily_quota(
        uid,
        "interview_stt",
        limit=DAILY_STT_CLIP_LIMIT,
        ttl_seconds=60,
        limit_detail=limit_detail,
    )
    committed = False

    try:
        try:
            result = await transcribe_audio_bytes(
                audio_bytes=audio_bytes,
                filename=filename,
                content_type=content_type,
                role=role,
                company=company,
            )
        except AudioTooLargeError as exc:
            raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=str(exc)) from exc
        except UnsupportedAudioError as exc:
            raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail=str(exc)) from exc
        except InvalidAudioError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        except STTUnavailableError as exc:
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc

        if result.get("text"):
            if not settings.DEBUG:
                used_today = commit_daily_quota(uid, "interview_stt", reservation)
                committed = True
            remaining = DAILY_STT_CLIP_LIMIT if settings.DEBUG else max(0, DAILY_STT_CLIP_LIMIT - used_today)
        else:
            remaining = DAILY_STT_CLIP_LIMIT if settings.DEBUG else max(0, DAILY_STT_CLIP_LIMIT - used_today)

        return {
            **result,
            "remaining_daily_clips": remaining,
        }
    finally:
        if not committed:
            release_daily_quota(uid, "interview_stt", reservation)


__all__ = [
    "get_interview_history",
    "get_interview_details",
    "delete_interview",
    "handle_websocket_connection",
    "transcribe_interview_audio",
]
