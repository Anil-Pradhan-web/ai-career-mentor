"""
Market vertical slice APIRouter.
"""
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.deps import get_current_user
from app.models.schemas import MarketTrendsResponse
from app.modules.auth.models import User
from app.modules.market import service

router = APIRouter()


@router.get("/config", summary="Returns dynamic configuration for all Wizards")
async def get_market_config():
    """Returns dynamic configuration for all Wizards (Market, Interview, Analysis)."""
    return service.get_config()


@router.get("/history", summary="Fetch saved market intelligence history")
async def get_market_history(
    limit: int = Query(10, ge=1, le=50, description="Maximum number of saved market analyses to return"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    return service.get_history(limit=limit, current_user=current_user, db=db)


@router.get(
    "/trends",
    response_model=MarketTrendsResponse,
    summary="Fetch deterministic, region-aware job market trends",
)
async def get_market_trends(
    role: str = Query(..., description="Target job role, e.g., 'Data Scientist'"),
    location: str = Query(..., description="Target location, e.g., 'Bangalore, India'"),
    seniority: Optional[str] = Query(None, description="Experience level, e.g., 'Senior'"),
    provider: Optional[str] = Query(None, description="LLM provider: 'groq' or 'openrouter'"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return await service.get_trends(
        role=role,
        location=location,
        seniority=seniority,
        current_user=current_user,
        db=db,
        provider=provider,
    )


@router.delete("/{analysis_id}", summary="Delete a saved market analysis")
async def delete_market_analysis(
    analysis_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Delete a specific market analysis."""
    return service.delete_analysis(
        analysis_id=analysis_id,
        current_user=current_user,
        db=db,
    )
