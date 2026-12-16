from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.limiter import limiter, AUTH_RATE_LIMIT
from app.modules.auth.schemas import (
    UserRegister,
    UserLogin,
    GoogleLogin,
    RefreshTokenRequest,
    TokenResponse,
)
from app.modules.auth import service

router = APIRouter()


@router.post("/register", response_model=TokenResponse, summary="Register a new user account")
@limiter.limit(AUTH_RATE_LIMIT)
def register(request: Request, user: UserRegister, db: Session = Depends(get_db)):
    return service.register_user(user, db)


@router.post("/login", response_model=TokenResponse, summary="Authenticate user with email and password")
@limiter.limit(AUTH_RATE_LIMIT)
def login(request: Request, user: UserLogin, db: Session = Depends(get_db)):
    return service.authenticate_user(user, db)


@router.post("/google", response_model=TokenResponse, summary="Sign in or sign up with Google OAuth")
@limiter.limit(AUTH_RATE_LIMIT)
def google_login(request: Request, data: GoogleLogin, db: Session = Depends(get_db)):
    return service.authenticate_google(data.credential, db)


@router.post("/refresh", response_model=TokenResponse, summary="Refresh expired access token")
@limiter.limit(AUTH_RATE_LIMIT)
def refresh_token(request: Request, body: RefreshTokenRequest, db: Session = Depends(get_db)):
    return service.refresh_access_token(body.refresh_token, db)


@router.post("/logout", summary="Revoke refresh token on logout")
@limiter.limit(AUTH_RATE_LIMIT)
def logout(request: Request, body: RefreshTokenRequest):
    revoked = service.revoke_refresh_token(body.refresh_token)
    return {"status": "ok", "revoked": revoked}

