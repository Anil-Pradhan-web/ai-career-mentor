"""
Canonical shared dependencies for ai-career-mentor.

Exports:
- get_db: Database session generator
- get_settings: Cached application settings
- oauth2_scheme: OAuth2 password bearer token scheme
- get_current_user: Dependency verifying JWT token and returning current User
- verify_admin_user: Dependency verifying that the authenticated user is an admin
"""

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import jwt, JWTError
from sqlalchemy.orm import Session

from app.core.config import get_settings, Settings
from app.core.database import get_db
from app.modules.auth.models import User
from app.core.security import SECRET_KEY, ALGORITHM

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Validate JWT access token and return the authenticated User model."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        if payload.get("type") == "refresh":
            raise credentials_exception
        user_id: str = payload.get("sub")
        if user_id is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise credentials_exception

    try:
        from app.core.observability import track_active_user
        track_active_user(user.id)
    except Exception:
        pass

    return user


def verify_admin_user(current_user: User = Depends(get_current_user)) -> User:
    """Verify that current_user has administrator privileges."""
    import os
    settings = get_settings()
    allowed_admins = {
        admin.strip().lower()
        for admin in [settings.ADMIN_EMAIL, os.getenv("ADMIN_EMAIL", "")]
        if admin and admin.strip()
    }
    user_email = (current_user.email or "").strip().lower()
    if not user_email or user_email not in allowed_admins:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: Admin access required",
        )
    return current_user


__all__ = [
    "get_db",
    "get_settings",
    "oauth2_scheme",
    "get_current_user",
    "verify_admin_user",
]
