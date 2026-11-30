import time
from typing import Any
from sqlalchemy.orm import Session
from jose import jwt, JWTError
from loguru import logger

from app.models.models import User, Resume
from app.core.security import ALGORITHM, SECRET_KEY


# Active session cache map
active_sessions = {}
_SESSION_MAX_AGE_SECONDS = 7200  # 2 hours


def _purge_stale_sessions():
    """Remove sessions older than SESSION_MAX_AGE to prevent memory leaks."""
    now = time.time()
    stale_keys = [
        k for k, v in active_sessions.items()
        if now - v.get("created_at", now) > _SESSION_MAX_AGE_SECONDS
    ]
    for k in stale_keys:
        del active_sessions[k]
    if stale_keys:
        logger.info(f"[interview] Purged {len(stale_keys)} stale sessions from memory.")


def _get_user_from_token(token: str | None, db: Session) -> User | None:
    """Decode JWT access token and retrieve the user (rejecting refresh tokens)."""
    if not token:
        return None
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        if payload.get("type") == "refresh":
            return None
        user_id = payload.get("sub")
    except JWTError:
        return None
    if not user_id:
        return None
    return db.query(User).filter(User.id == user_id).first()


def extract_session_meta(chat_history: list | None) -> dict[str, Any]:
    """Extract persisted interview metadata envelope from chat_history JSON if present."""
    if not isinstance(chat_history, list):
        return {}
    for entry in chat_history:
        if isinstance(entry, dict) and entry.get("role") == "system" and entry.get("type") == "session_meta":
            return dict(entry)
    return {}


def upsert_session_meta(chat_history: list | None, meta: dict[str, Any]) -> list[dict[str, Any]]:
    """Return a fresh chat_history list with an updated system session_meta entry at index 0."""
    body = [
        dict(entry)
        for entry in (chat_history or [])
        if isinstance(entry, dict) and entry.get("type") != "session_meta"
    ]
    meta_entry = {
        **meta,
        "role": "system",
        "type": "session_meta",
    }
    return [meta_entry] + body


def visible_chat_history(chat_history: list | None) -> list[dict[str, Any]]:
    """Return user/interviewer frames from chat_history, excluding internal session_meta."""
    if not isinstance(chat_history, list):
        return []
    return [
        entry
        for entry in chat_history
        if isinstance(entry, dict) and entry.get("type") != "session_meta"
    ]


def build_compressed_resume_summary(resume: Resume | None, current_user: User, candidate_name: str | None = None) -> str:
    """Builds a structured, token-efficient resume summary from the database record."""
    if not resume:
        return ""
    
    parsed = resume.parsed_content or {}
    tech_skills = ", ".join(parsed.get("technical_skills", []))
    soft_skills = ", ".join(parsed.get("soft_skills", []))
    exp = parsed.get("years_of_experience", 0.0)
    strengths = "\n- ".join(parsed.get("top_strengths", []))
    gaps = "\n- ".join(parsed.get("skill_gaps", []))
    
    # Look for common headers to target experience / projects sections specifically
    raw_text = resume.raw_text or ""
    projects_summary = ""
    if raw_text:
        lower_text = raw_text.lower()
        target_idx = 0
        for keyword in ["project", "experience", "work history", "employment"]:
            idx = lower_text.find(keyword)
            if idx != -1:
                # Offset slightly backward to capture headings/titles
                target_idx = max(0, idx - 100)
                break
        projects_summary = raw_text[target_idx:target_idx + 3000].strip()
        
    name = candidate_name or current_user.name
    return (
        f"Candidate Name: {name}\n"
        f"Years of Experience: {exp}\n"
        f"Technical Skills: {tech_skills}\n"
        f"Soft Skills: {soft_skills}\n"
        f"Top Strengths:\n- {strengths}\n"
        f"Identified Gaps:\n- {gaps}\n\n"
        f"COMPRESSED EXPERIENCE & PROJECTS:\n"
        f"{projects_summary}"
    )

