"""
Interview API Router — WebSocket streaming endpoint and REST session management.
"""
from fastapi import APIRouter, WebSocket, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.deps import get_current_user
from app.modules.interview import service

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
    "get_interview_history",
    "get_interview_details",
    "delete_interview",
]
