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

    return create_token_pair(db_user)


_revoked_jti_lock = __import__("threading").Lock()
_revoked_jtis: Dict[str, float] = {}


def reset_revoked_jti_cache() -> None:
    """Clear the in-memory refresh token JTI blacklist (for tests)."""
    with _revoked_jti_lock:
        _revoked_jtis.clear()


def _consume_refresh_jti(jti: str, exp: Any) -> bool:
    """Atomically mark a refresh token JTI as consumed/revoked.

    Returns True on first consumption, or False if the JTI was already used/revoked.
    """
    import time
    from app.core import rate_limit

    now = time.time()
    ttl = (
        max(1, int(float(exp) - now))
        if isinstance(exp, (int, float))
        else get_settings().REFRESH_TOKEN_EXPIRE_DAYS * 86400
    )

    redis_client = rate_limit.redis_client
    if redis_client is not None:
        try:
            was_set = redis_client.set(f"auth_revoked_jti:{jti}", "1", ex=ttl, nx=True)
            return bool(was_set)
        except Exception as exc:
            logger.warning(f"Redis JTI revocation unavailable, falling back to memory: {exc}")

    with _revoked_jti_lock:
        if len(_revoked_jtis) > 4096:
            expired = [k for k, expires_at in _revoked_jtis.items() if expires_at <= now]
            for k in expired:
                _revoked_jtis.pop(k, None)
        existing_exp = _revoked_jtis.get(jti)
        if existing_exp is not None and existing_exp > now:
            return False
        _revoked_jtis[jti] = now + ttl
        return True


def revoke_refresh_token(refresh_token: str) -> bool:
    """Explicitly revoke a refresh token (best-effort on logout)."""
    if not refresh_token or not refresh_token.strip():
        return False
    try:
        payload = jwt.decode(refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        return False
    if payload.get("type") != "refresh":
        return False
    jti = payload.get("jti")
    if not jti:
        return False
    return _consume_refresh_jti(str(jti), payload.get("exp"))


def authenticate_google(credential: str, db: Session) -> Dict[str, Any]:
    """Authenticate a user via Google OAuth (ID token or access token)."""
    settings = get_settings()
    if settings.APP_ENV == "production" and not (settings.GOOGLE_CLIENT_ID or "").strip():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google OAuth is not configured on the server",
        )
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

        if idinfo.get("email_verified") is not True:
            raise ValueError("Google account email is not verified")

        email = (idinfo.get("email") or "").strip().lower()
        if not email:
            raise ValueError("Google token did not include an email address")
        name = idinfo.get("name", email.split("@")[0])

        db_user = db.query(User).filter(User.email == email).first()
        if not db_user:
            db_user = User(name=name, email=email, hashed_pw=None)
            db.add(db_user)
            db.commit()
            db.refresh(db_user)

        return create_token_pair(db_user)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Google Auth Error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Google authentication failed: {str(e)}",
        )


def refresh_access_token(refresh_token: str, db: Session) -> Dict[str, Any]:
    """Validate refresh token and issue a new token pair with single-use rotation."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate refresh token",
    )
    try:
        payload = jwt.decode(refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
        if payload.get("type") != "refresh":
            raise credentials_exception
        user_id = payload.get("sub")
        jti = payload.get("jti")
        if not user_id or not jti:
            raise credentials_exception
        if not _consume_refresh_jti(str(jti), payload.get("exp")):
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    db_user = db.query(User).filter(User.id == user_id).first()
    if not db_user:
        raise credentials_exception

    return create_token_pair(db_user)

