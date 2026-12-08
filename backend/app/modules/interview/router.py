"""
Interview API Router — WebSocket streaming endpoint and REST session management.
"""
from typing import Optional
from fastapi import APIRouter, WebSocket, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.limiter import limiter
from app.core.voice.stt_engine import MAX_STT_AUDIO_BYTES
from app.api.deps import get_current_user
from app.modules.interview import service
from app.modules.interview.schemas import InterviewTranscribeResponse

router = APIRouter()


@router.websocket("/ws/{session_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    session_id: str,
    role: str = "Software Engineer",
    company: str = "A top tech company",
    company_style: str | None = None,
    company_tier: str | None = "other",
    token: str | None = None,
    provider: str = Query("groq"),
    tts_enabled: bool = Query(True),
):
    """Establishes the WebSocket connection and delegates execution to core service."""
    await service.handle_websocket_connection(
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


@router.post("/transcribe", response_model=InterviewTranscribeResponse)
@limiter.limit("20/minute")
async def transcribe_interview_audio(
    request: Request,
    file: UploadFile = File(...),
    role: Optional[str] = Form(None),
    company: Optional[str] = Form(None),
    current_user=Depends(get_current_user),
):
    """Transcribe a recorded interview answer clip using Groq Whisper Turbo with Gemini failover."""
    try:
        audio_bytes = await file.read(MAX_STT_AUDIO_BYTES + 1)
    finally:
        await file.close()

    if len(audio_bytes) > MAX_STT_AUDIO_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Audio clip exceeds the 10 MB maximum upload size.",
        )

    return await service.transcribe_interview_audio(
        audio_bytes=audio_bytes,
        filename=file.filename,
        content_type=file.content_type,
        user_id=current_user.id,
        role=role,
        company=company,
    )


@router.get("/history")
def get_interview_history(
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Fetch previous mock interviews for the user."""
    return service.get_interview_history(db=db, user_id=current_user.id)


@router.get("/{session_id}")
def get_interview_details(
    session_id: str,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Fetch full details of a specific interview session including chat history."""
    return service.get_interview_details(db=db, session_id=session_id, user_id=current_user.id)


@router.delete("/{session_id}")
def delete_interview(
    session_id: str,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete a specific interview session."""
    return service.delete_interview(db=db, session_id=session_id, user_id=current_user.id)


__all__ = [
    "router",
    "websocket_endpoint",
    "transcribe_interview_audio",
    "get_interview_history",
    "get_interview_details",
    "delete_interview",
]
