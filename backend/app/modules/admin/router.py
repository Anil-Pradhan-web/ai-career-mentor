from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.deps import get_current_user, verify_admin_user
from app.core.limiter import limiter
from app.modules.auth.models import User
from app.modules.admin import service

router = APIRouter()


@router.get("/metrics", summary="Retrieve all real-time observability metrics")
@limiter.exempt
async def get_admin_metrics(
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(verify_admin_user),
):
    return service.get_admin_metrics_data(db)

