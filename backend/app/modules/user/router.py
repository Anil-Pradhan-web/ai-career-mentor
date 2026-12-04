from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.deps import get_current_user
from app.modules.auth.models import User
from app.modules.user import service

router = APIRouter()


@router.get("/stats", summary="Get user dashboard stats from DB")
async def get_user_stats(
    tz_offset: int = Query(0, ge=-840, le=840, description="Client UTC offset in minutes (Date.getTimezoneOffset())"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return service.get_user_dashboard_stats(current_user, db, tz_offset=tz_offset)


@router.get("/profile", summary="Get current user profile")
async def get_user_profile(
    current_user: User = Depends(get_current_user),
):
    return {
        "id": current_user.id,
        "name": current_user.name,
        "email": current_user.email,
        "created_at": current_user.created_at.isoformat() if current_user.created_at else None,
    }

