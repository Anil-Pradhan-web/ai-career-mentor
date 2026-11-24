"""
LinkedIn vertical slice APIRouter.
"""
from typing import Any
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.deps import get_current_user
from app.modules.linkedin.schemas import LinkedInOptimizeRequest
from app.modules.linkedin import service

router = APIRouter()


@router.post("/optimize", summary="Generate LinkedIn profile optimization strategy")
async def optimize_linkedin(
    req: LinkedInOptimizeRequest,
    current_user: Any = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Generates a LinkedIn profile optimization strategy for the target role."""
    return await service.optimize_linkedin_profile(req, current_user, db)


__all__ = [
    "router",
    "optimize_linkedin",
]

