"""
Market domain service & agent logic.

Single source of truth for market intelligence analysis, LLM agent prompting,
and history/record persistence operations.
"""
import json
from typing import Optional

from fastapi import HTTPException
from loguru import logger
from sqlalchemy.orm import Session

from app.core.activity import log_activity
from app.core.market.service import (
    get_market_intelligence,
    CITY_TO_COUNTRY,
    EXPERIENCE_MULTIPLIERS,
)
from app.core.market.history import save_market_analysis
from app.core.rate_limit import commit_daily_quota, release_daily_quota, reserve_daily_quota
from app.modules.market.models import MarketAnalysis
from app.modules.auth.models import User
from app.modules.market.schemas import MarketTrendsModel

_MARKET_SYSTEM_PROMPT = """You are a Senior Tech Market Intelligence Analyst.
Normalize the provided market context without fabricating statistics or inventing companies/salaries. Return ONLY valid JSON."""


def _normalize_market_enrichment(data: dict) -> dict:
    """Normalize optional tactics/signals shapes cleanly without injecting canned boilerplate."""
    result = dict(data)
    raw_nt = result.get("negotiation_tactics")
    if isinstance(raw_nt, list):
        clean_items = [str(item).strip() for item in raw_nt if str(item).strip()]
        if clean_items:
            tactics = {}
            if len(clean_items) > 0:
                tactics["base_salary_leverage"] = clean_items[0]
            if len(clean_items) > 1:
                tactics["equity_and_bonuses"] = clean_items[1]
            if len(clean_items) > 2:
                tactics["counter_offer_playbook"] = clean_items[2]
            result["negotiation_tactics"] = tactics or None
        else:
            result["negotiation_tactics"] = None
    elif isinstance(raw_nt, dict):
        cleaned = {k: v for k, v in raw_nt.items() if v}
        result["negotiation_tactics"] = cleaned or None
    else:
        result["negotiation_tactics"] = None

    raw_es = result.get("emerging_signals")
    if isinstance(raw_es, list) and len(raw_es) > 0 and isinstance(raw_es[0], str):
        converted = []
        for idx, sig in enumerate(raw_es):
            text = str(sig).strip()
            if not text:
                continue
            converted.append({
                "domain": text.split(":")[0].strip() if ":" in text else f"Signal {idx + 1}",
                "growth_factor": None,
                "recommended_focus": text.split(":", 1)[1].strip() if ":" in text else text,
            })
        result["emerging_signals"] = converted
    elif not isinstance(raw_es, list):
        result["emerging_signals"] = []

    return result


def run_market_agent(
    role: str,
    location: str,
    deterministic_data: dict,
    provider: Optional[str] = None,
) -> dict:
    """
    Normalize retrieved market intelligence while strictly preserving live Tavily search data.
    Never overwrites live search metrics or injects canned mock/boilerplate strings.
    """
    if deterministic_data.get("is_live") is False:
        return _normalize_market_enrichment(deterministic_data)

    # Live data already comes from the single search-grounded LLM pass in core/market/service.py;
    # avoid making a redundant ungrounded second LLM call.
    if deterministic_data.get("sources") or deterministic_data.get("top_skills_freq"):
        return _normalize_market_enrichment(deterministic_data)

    from app.core import llm_client
    user_content = (
        f"ROLE: {role}\n"
        f"LOCATION: {location}\n\n"
        f"DETERMINISTIC MARKET DATA:\n{json.dumps(deterministic_data, indent=2)}"
    )
    result = llm_client.run_market_agent(
        system_prompt=_MARKET_SYSTEM_PROMPT,
        user_content=user_content,
        response_model=MarketTrendsModel,
        provider=provider,
    )
    if hasattr(result, "model_dump"):
        result = result.model_dump()

    final_result = {**deterministic_data}
    if isinstance(result, dict):
        for k, v in result.items():
            if v not in (None, "", [], {}):
                final_result[k] = v

    return _normalize_market_enrichment(final_result)


def get_config() -> dict:
    """Returns dynamic configuration for all Wizards (Market, Interview, Analysis)."""
    from app.core.interview.constants import TARGET_ROLES, COMPANY_PROFILES, TARGET_LOCATIONS

    seniorities = []
    for s in EXPERIENCE_MULTIPLIERS.keys():
        if s == "mid":
            seniorities.append("Middle")
        else:
            seniorities.append(s.capitalize())

    return {
        "locations": TARGET_LOCATIONS,
        "roles": TARGET_ROLES,
        "companies": COMPANY_PROFILES,
        "seniorities": seniorities,
    }


def get_history(
    limit: int,
    current_user: User,
    db: Session,
) -> list[dict]:
    """Fetch saved market intelligence history for the current user."""
    records = (
        db.query(MarketAnalysis)
        .filter(MarketAnalysis.user_id == current_user.id)
        .order_by(MarketAnalysis.created_at.desc())
        .limit(limit)
        .all()
    )

    return [
        {
            "id": record.id,
            "target_role": record.target_role,
            "location": record.location,
            "analysis": record.analysis or {},
            "created_at": record.created_at.isoformat() if record.created_at else None,
        }
        for record in records
    ]


async def get_trends(
    role: str,
    location: str,
    seniority: Optional[str],
    current_user: User,
    db: Session,
    provider: Optional[str] = None,
) -> dict:
    """Fetch deterministic, region-aware job market trends and persist analysis."""
    reservation = reserve_daily_quota(current_user.id, "market")
    committed = False
    try:
        data = await get_market_intelligence(role, location, provider, seniority)
        data = _normalize_market_enrichment(data)

        if data.get("is_live"):
            save_market_analysis(db, current_user.id, role, location, data)
            commit_daily_quota(current_user.id, "market", reservation)
            committed = True
            log_activity(db, current_user.id, f"Researched Market for {role}", "market")
        else:
            logger.warning("market/trends returned unavailable state (is_live=False) — skipping quota charge.")

        return data
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Market trends pipeline failed")
        raise HTTPException(status_code=500, detail=f"Market error: {exc}")
    finally:
        if not committed:
            release_daily_quota(current_user.id, "market", reservation)


def delete_analysis(
    analysis_id: str,
    current_user: User,
    db: Session,
) -> dict:
    """Delete a specific market analysis."""
    analysis = db.query(MarketAnalysis).filter(
        MarketAnalysis.id == analysis_id,
        MarketAnalysis.user_id == current_user.id
    ).first()

    if not analysis:
        raise HTTPException(status_code=404, detail="Market analysis not found")

    db.delete(analysis)
    db.commit()
    return {"message": "Market analysis deleted successfully"}


# Aliases for backward compatibility and diverse import patterns
get_market_config = get_config
get_market_trends = get_trends
get_market_history = get_history
delete_market_analysis = delete_analysis
