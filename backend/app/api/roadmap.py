"""
Roadmap API — Backward compatibility shim re-exporting from app.modules.roadmap.
"""
from app.modules.roadmap.router import router
from app.modules.roadmap.models import CareerRoadmap
from app.modules.roadmap.schemas import (
    RoadmapRequest,
    RoadmapResponse,
    RoadmapWeek,
)
from app.modules.roadmap.service import (
    # Database helper functions
    _save_cached_roadmap_record,
    _get_latest_resume_content,
    _save_new_roadmap_record,
    _get_roadmap_history,
    _delete_roadmap_record,
    _toggle_week_record,
    # Route / Service handlers
    generate_roadmap,
    get_roadmap_history,
    get_history,
    delete_roadmap,
    toggle_week,
    # Re-exported agent and helper functions
    run_roadmap_structure,
    run_roadmap_details_batch,
    _parse_agent_json,
    _normalise_week,
    _generate_fallback_roadmap,
    _build_validated_weeks,
    _validate_skill_gap_coverage,
)

__all__ = [
    "router",
    "CareerRoadmap",
    "RoadmapRequest",
    "RoadmapResponse",
    "RoadmapWeek",
    "_save_cached_roadmap_record",
    "_get_latest_resume_content",
    "_save_new_roadmap_record",
    "_get_roadmap_history",
    "_delete_roadmap_record",
    "_toggle_week_record",
    "generate_roadmap",
    "get_roadmap_history",
    "get_history",
    "delete_roadmap",
    "toggle_week",
    "run_roadmap_structure",
    "run_roadmap_details_batch",
    "_parse_agent_json",
    "_normalise_week",
    "_generate_fallback_roadmap",
    "_build_validated_weeks",
    "_validate_skill_gap_coverage",
]
