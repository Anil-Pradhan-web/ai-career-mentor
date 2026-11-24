"""
Roadmap slice router — thin presentation layer.
"""
from typing import Optional
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.deps import get_current_user, get_db
from app.modules.auth.models import User
from app.modules.roadmap.schemas import RoadmapRequest, RoadmapResponse
from app.modules.roadmap import service

router = APIRouter()


@router.post(
    "/generate",
    response_model=RoadmapResponse,
    summary="Generate a week-by-week career learning roadmap",
)
async def generate_roadmap(
    body: RoadmapRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RoadmapResponse:
    return await service.generate_roadmap(body, current_user, db)


@router.get("/history", summary="Fetch previous roadmaps for the user")
async def get_roadmap_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return await service.get_history(current_user, db)


@router.delete("/{roadmap_id}", summary="Delete a specific roadmap")
async def delete_roadmap(
    roadmap_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return await service.delete_roadmap(roadmap_id, current_user, db)


@router.put("/{roadmap_id}/toggle-week/{week_number}", summary="Toggle week completion status")
async def toggle_week(
    roadmap_id: str,
    week_number: int,
    completed: Optional[bool] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return await service.toggle_week(roadmap_id, week_number, completed, current_user, db)
