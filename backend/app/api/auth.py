# Re-export for backward compatibility
from app.modules.auth.router import router
from app.modules.auth.models import User
from app.modules.auth.schemas import (
    UserRegister,
    UserLogin,
    GoogleLogin,
    RefreshTokenRequest,
    TokenResponse,
)
from app.modules.auth.service import (
    create_token_pair as _token_pair,
    register_user,
    authenticate_user,
    authenticate_google,
    refresh_access_token,
)

__all__ = [
    "router",
    "User",
    "UserRegister",
    "UserLogin",
    "GoogleLogin",
    "RefreshTokenRequest",
    "TokenResponse",
    "_token_pair",
]
