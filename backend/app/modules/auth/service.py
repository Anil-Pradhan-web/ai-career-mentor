from typing import Dict, Any, Optional
from sqlalchemy.orm import Session
from fastapi import HTTPException, status
from loguru import logger
from jose import JWTError, jwt
import httpx
from google.oauth2 import id_token
from google.auth.transport import requests

from app.core.config import get_settings
from app.core.security import (
    get_password_hash,
    verify_password,
    create_access_token,
    create_refresh_token,
    SECRET_KEY,
    ALGORITHM,
)
from app.core.observability import track_user_registration, set_sentry_user
from app.modules.auth.models import User
from app.modules.auth.schemas import UserRegister, UserLogin


def create_token_pair(user: User) -> Dict[str, Any]:
    """Generate access and refresh token pair for a user."""
    payload = {"sub": str(user.id)}
    return {
        "access_token": create_access_token(data=payload),
        "refresh_token": create_refresh_token(data=payload),
        "token_type": "bearer",
        "name": user.name,
        "email": user.email,
    }


def register_user(user_in: UserRegister, db: Session) -> Dict[str, Any]:
    """Register a new user with hashed password."""
    email_clean = user_in.email.strip().lower()
    db_user = db.query(User).filter(User.email == email_clean).first()
    if db_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered",
        )

    hashed_pw = get_password_hash(user_in.password)
    new_user = User(name=user_in.name, email=email_clean, hashed_pw=hashed_pw)
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    track_user_registration()
    set_sentry_user(new_user.id, new_user.email)
    return create_token_pair(new_user)


def authenticate_user(user_in: UserLogin, db: Session) -> Dict[str, Any]:
    """Authenticate an existing user with email and password."""
    email_clean = user_in.email.strip().lower()
    db_user = db.query(User).filter(User.email == email_clean).first()
    if not db_user or not db_user.hashed_pw:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    if not verify_password(user_in.password, db_user.hashed_pw):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    set_sentry_user(db_user.id, db_user.email)
    return create_token_pair(db_user)


def authenticate_google(credential: str, db: Session) -> Dict[str, Any]:
    """Authenticate a user via Google OAuth (ID token or access token)."""
    settings = get_settings()
    token_str = credential.strip()
    try:
        # Check if access token ('ya29.' or not standard JWT)
        if token_str.startswith("ya29.") or token_str.count(".") < 2:
            resp = httpx.get(
                "https://www.googleapis.com/oauth2/v3/userinfo",
                headers={"Authorization": f"Bearer {token_str}"},
                timeout=10.0,
            )
            if resp.status_code != 200:
                raise ValueError(f"Google Access Token verification failed ({resp.status_code})")
            idinfo = resp.json()
        else:
            idinfo = id_token.verify_oauth2_token(
                token_str,
                requests.Request(),
                settings.GOOGLE_CLIENT_ID,
                clock_skew_in_seconds=10,
            )

        email = idinfo["email"].strip().lower()
        name = idinfo.get("name", email.split("@")[0])

        db_user = db.query(User).filter(User.email == email).first()
        if not db_user:
            db_user = User(name=name, email=email, hashed_pw=None)
            db.add(db_user)
            db.commit()
            db.refresh(db_user)
            track_user_registration()

        set_sentry_user(db_user.id, db_user.email)
        return create_token_pair(db_user)

    except Exception as e:
        logger.error(f"Google Auth Error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Google authentication failed: {str(e)}",
        )


def refresh_access_token(refresh_token: str, db: Session) -> Dict[str, Any]:
    """Validate refresh token and issue a new token pair."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate refresh token",
    )
    try:
        payload = jwt.decode(refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
        if payload.get("type") != "refresh":
            raise credentials_exception
        user_id = payload.get("sub")
        if not user_id:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    db_user = db.query(User).filter(User.id == user_id).first()
    if not db_user:
        raise credentials_exception

    return create_token_pair(db_user)

