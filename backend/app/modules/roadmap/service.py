"""
Roadmap domain service & business logic.

Single source of truth for roadmap generation, AI orchestration,
caching, progress tracking, and database persistence operations.
"""
import asyncio
import copy
import hashlib
import json
import sys
from typing import Any, Dict, List, Optional

from fastapi import HTTPException
from loguru import logger
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.core.activity import log_activity
from app.core.cache import get_cached_response, set_cached_response
from app.core.rate_limit import check_daily_limit, increment_usage
from app.core.search_engine import enrich_weeks_with_resources
from app.modules.roadmap.models import CareerRoadmap
from app.modules.roadmap.schemas import RoadmapRequest, RoadmapResponse, RoadmapWeek

# ── Re-exports from core.roadmap (used by workflow.py and tests) ─────────────
from app.core.roadmap.agents import (
    run_roadmap_structure,
    run_roadmap_details_batch,
)
from app.core.roadmap.helpers import (
    parse_agent_json as _parse_agent_json,
    normalise_week as _normalise_week,
    generate_fallback_roadmap as _generate_fallback_roadmap,
    build_validated_weeks as _build_validated_weeks,
    validate_skill_gap_coverage as _validate_skill_gap_coverage,
)


def _resolve_runner_structure():
    """Resolve run_roadmap_structure dynamically to respect unittest.mock.patch on app.api.roadmap."""
    shim = sys.modules.get("app.api.roadmap")
    if shim and hasattr(shim, "run_roadmap_structure"):
        return getattr(shim, "run_roadmap_structure")
    return run_roadmap_structure


def _resolve_runner_details_batch():
    """Resolve run_roadmap_details_batch dynamically to respect unittest.mock.patch on app.api.roadmap."""
    shim = sys.modules.get("app.api.roadmap")
    if shim and hasattr(shim, "run_roadmap_details_batch"):
        return getattr(shim, "run_roadmap_details_batch")
    return run_roadmap_details_batch


# ── DB Transaction Helpers ───────────────────────────────────────────────────

def _save_cached_roadmap_record(db: Session, user_id: str, target_role: str, steps_data: list):
    roadmap_record = CareerRoadmap(
        user_id=user_id,
        target_role=target_role,
        steps=steps_data
    )
    db.add(roadmap_record)
    db.commit()
    db.refresh(roadmap_record)
    return roadmap_record.id


def _get_latest_resume_content(db: Session, user_id: str):
    from app.models.models import Resume
    resume = db.query(Resume).filter(Resume.user_id == user_id).order_by(Resume.uploaded_at.desc()).first()
    return resume.parsed_content if (resume and resume.parsed_content) else None


def _save_new_roadmap_record(db: Session, user_id: str, target_role: str, steps_data: list):
    roadmap_record = CareerRoadmap(
        user_id=user_id,
        target_role=target_role,
        steps=steps_data
    )
    db.add(roadmap_record)
    db.commit()
    db.refresh(roadmap_record)
    return roadmap_record.id


def _get_roadmap_history(db: Session, user_id: str):
    return db.query(CareerRoadmap).filter(CareerRoadmap.user_id == user_id).order_by(CareerRoadmap.created_at.desc()).all()


def _delete_roadmap_record(db: Session, roadmap_id: str, user_id: str) -> bool:
    roadmap = db.query(CareerRoadmap).filter(
        CareerRoadmap.id == roadmap_id,
        CareerRoadmap.user_id == user_id
    ).first()
    if not roadmap:
        return False
    db.delete(roadmap)
    db.commit()
    return True


def _toggle_week_record(db: Session, roadmap_id: str, user_id: str, week_number: int, completed: Optional[bool]):
    roadmap = db.query(CareerRoadmap).filter(
        CareerRoadmap.id == roadmap_id,
        CareerRoadmap.user_id == user_id
    ).first()
    if not roadmap:
        return None

    steps = roadmap.steps
    if isinstance(steps, str):
        steps = json.loads(steps)

    steps = list(steps or [])
    found = False
    for step in steps:
        if isinstance(step, dict) and step.get("week") == week_number:
            if completed is not None:
                step["completed"] = completed
            else:
                step["completed"] = not step.get("completed", False)
            found = True
            break

    if not found:
        return False

    roadmap.steps = copy.deepcopy(steps)
    flag_modified(roadmap, "steps")
    db.add(roadmap)
    db.commit()
    db.refresh(roadmap)
    return roadmap.steps


# ── Business Logic Operations ────────────────────────────────────────────────

async def generate_roadmap(
    body: RoadmapRequest,
    current_user: Any,
    db: Session,
) -> RoadmapResponse:
    try:
        check_daily_limit(current_user.id, "roadmap")

        target_role = body.target_role.strip()
        skill_gaps = [s.strip() for s in body.skill_gaps if s.strip()]

        if not target_role:
            raise HTTPException(status_code=400, detail="target_role must not be empty.")
        if not skill_gaps:
            raise HTTPException(status_code=400, detail="skill_gaps list must not be empty.")

        logger.info(f"roadmap/generate: role='{target_role}' | gaps={skill_gaps}")

        req_exp_level = getattr(body, "experience_level", "intermediate") or "intermediate"
        req_style = getattr(body, "learning_style", "balanced") or "balanced"

        resume_analysis = await asyncio.to_thread(_get_latest_resume_content, db, current_user.id)
        resume_hash = hashlib.sha256(json.dumps(resume_analysis, sort_keys=True).encode("utf-8")).hexdigest() if resume_analysis else "no_resume"

        gaps_key = "-".join(sorted(skill_gaps))
        cached_weeks_dicts = get_cached_response("roadmap_v7", target_role, gaps_key, body.provider, req_exp_level, req_style, resume_hash)
        if cached_weeks_dicts:
            weeks_objs = [RoadmapWeek(**w) for w in cached_weeks_dicts]
            steps_data = []
            for w in cached_weeks_dicts:
                w["experience_level"] = req_exp_level
                steps_data.append(w)

            roadmap_id = await asyncio.to_thread(
                _save_cached_roadmap_record,
                db,
                current_user.id,
                target_role,
                steps_data
            )

            increment_usage(current_user.id, "roadmap")
            await asyncio.to_thread(
                log_activity,
                db,
                current_user.id,
                f"Generated Roadmap for {target_role} (Cached)",
                "roadmap"
            )
            return RoadmapResponse(id=roadmap_id, target_role=target_role, weeks=weeks_objs)

        structure_runner = _resolve_runner_structure()
        structure = await asyncio.to_thread(
            structure_runner,
            target_role=target_role,
            skill_gaps=skill_gaps,
            market_trend="Stable",
            provider=body.provider,
            resume_analysis=resume_analysis,
            experience_level=req_exp_level,
            learning_style=req_style,
        )

        used_fallback = False
        if not structure:
            logger.warning("roadmap: structure empty, using programmatic fallback")
            weeks = _generate_fallback_roadmap(target_role, skill_gaps)
            used_fallback = True
        else:
            has_details = any(w.get("mini_project") and len(str(w.get("mini_project"))) > 15 for w in structure)
            if has_details:
                raw_weeks = structure
            else:
                chunk_1 = structure[0:4]
                chunk_2 = structure[4:]

                details_runner = _resolve_runner_details_batch()
                batch_results = await asyncio.gather(
                    asyncio.to_thread(details_runner, chunk_1, target_role, body.provider),
                    asyncio.to_thread(details_runner, chunk_2, target_role, body.provider),
                )

                raw_weeks = []
                for batch in batch_results:
                    raw_weeks.extend(batch)

            try:
                weeks = _build_validated_weeks(
                    json.dumps(raw_weeks),
                    target_role=target_role,
                    skill_gaps=skill_gaps,
                )
                weeks, _repaired = _validate_skill_gap_coverage(weeks, skill_gaps)
            except (ValueError, Exception) as parse_err:
                logger.warning(f"roadmap: batch parse failed ({parse_err}), attempting repair via fallback")
                repair_runner = _resolve_runner_structure()
                repair_structure = await asyncio.to_thread(
                    repair_runner, target_role=target_role, skill_gaps=skill_gaps, provider=body.provider
                )
                if repair_structure:
                    try:
                        weeks = _build_validated_weeks(
                            json.dumps(repair_structure[:8]),
                            target_role=target_role,
                            skill_gaps=skill_gaps,
                        )
                        weeks, _repaired = _validate_skill_gap_coverage(weeks, skill_gaps)
                    except Exception:
                        weeks = _generate_fallback_roadmap(target_role, skill_gaps)
                        used_fallback = True
                else:
                    weeks = _generate_fallback_roadmap(target_role, skill_gaps)
                    used_fallback = True

        logger.info(f"roadmap/generate: built {len(weeks)}-week roadmap for '{target_role}'. Enriching resources...")

        enriched_weeks = await asyncio.to_thread(enrich_weeks_with_resources, weeks)
        weeks_objs = [RoadmapWeek(**w) for w in enriched_weeks]

        roadmap_id = None
        try:
            steps_data = []
            for w in weeks_objs:
                w_dict = w.model_dump()
                w_dict["experience_level"] = req_exp_level
                steps_data.append(w_dict)

            roadmap_id = await asyncio.to_thread(
                _save_new_roadmap_record,
                db,
                current_user.id,
                target_role,
                steps_data
            )
        except Exception as db_err:
            logger.error(f"Failed to save roadmap to DB for user {current_user.id}: {db_err}")

        if used_fallback:
            logger.warning("roadmap/generate used programmatic fallback — skipping cache write and quota increment.")
            await asyncio.to_thread(
                log_activity,
                db,
                current_user.id,
                f"Generated Roadmap for {target_role} (Fallback)",
                "roadmap"
            )
        else:
            set_cached_response("roadmap_v7", [w.model_dump() for w in weeks_objs], target_role, gaps_key, body.provider, req_exp_level, req_style, resume_hash)
            await asyncio.to_thread(
                log_activity,
                db,
                current_user.id,
                f"Generated Roadmap for {target_role}",
                "roadmap"
            )
            increment_usage(current_user.id, "roadmap")

        return RoadmapResponse(id=roadmap_id, target_role=target_role, weeks=weeks_objs)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in generate_roadmap: {str(e)}")
        raise HTTPException(status_code=500, detail="An error occurred while generating the roadmap.")


async def get_history(current_user: Any, db: Session) -> Dict[str, Any]:
    roadmaps = await asyncio.to_thread(_get_roadmap_history, db, current_user.id)
    return {
        "history": [
            {
                "id": r.id,
                "target_role": r.target_role,
                "created_at": r.created_at.isoformat(),
                "weeks": json.loads(r.steps) if isinstance(r.steps, str) else r.steps
            }
            for r in roadmaps
        ]
    }

get_roadmap_history = get_history


async def delete_roadmap(roadmap_id: str, current_user: Any, db: Session) -> Dict[str, str]:
    success = await asyncio.to_thread(_delete_roadmap_record, db, roadmap_id, current_user.id)
    if not success:
        raise HTTPException(status_code=404, detail="Roadmap not found")
    return {"message": "Roadmap deleted successfully"}


async def toggle_week(
    roadmap_id: str,
    week_number: int,
    completed: Optional[bool],
    current_user: Any,
    db: Session,
) -> Dict[str, Any]:
    updated_steps = await asyncio.to_thread(
        _toggle_week_record,
        db,
        roadmap_id,
        current_user.id,
        week_number,
        completed
    )

    if updated_steps is None:
        raise HTTPException(status_code=404, detail="Roadmap not found")
    if updated_steps is False:
        raise HTTPException(status_code=404, detail=f"Week {week_number} not found in this roadmap")

    return {
        "message": f"Week {week_number} completion updated",
        "weeks": updated_steps
    }
