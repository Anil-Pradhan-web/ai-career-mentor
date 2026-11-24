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
from app.core.rate_limit import check_daily_limit, increment_usage
from app.modules.market.models import MarketAnalysis
from app.modules.auth.models import User
from app.modules.market.schemas import MarketTrendsModel

_MARKET_SYSTEM_PROMPT = """You are a Senior Tech Market Intelligence Analyst.
Analyze the role, location, and market context, then return ONLY valid JSON matching this schema:
{
  "role": "<role>",
  "location": "<location>",
  "salary_range": {"min": null, "max": null, "formatted": "<salary range>"},
  "market_trend": "High demand",
  "hiring_volume": "Actively Hiring",
  "hiring_companies": [{"name": "<company>", "hiring_volume": "Active openings"}],
  "top_skills_freq": [{"skill": "<skill>", "frequency": 80}],
  "summary": "2-3 sentence strategic market overview combining compensation benchmarks, hiring demand, and core tech stacks.",
  "negotiation_tactics": [
    "Anchor initial counter-offers 15-20% above base quotes using regional salary percentiles",
    "Negotiate signing bonuses or early equity vesting cliffs when holding multiple offers",
    "Highlight niche architectural competencies to push compensation toward the upper band"
  ],
  "emerging_signals": [
    "Rapid adoption of AI-accelerated workflows and autonomous agents",
    "Emphasis on distributed tracing, low-latency APIs, and cloud cost efficiency",
    "Shift toward end-to-end containerized deployments and automated CI/CD ownership"
  ]
}
Rules:
- market_trend must be 'High demand', 'Stable demand', or 'Moderate demand'.
- Output ONLY valid JSON.
"""


def run_market_agent(
    role: str,
    location: str,
    deterministic_data: dict,
    provider: Optional[str] = None,
) -> dict:
    """
    Market Intelligence Agent.

    Takes deterministic market data and enriches it with LLM-formatted
    summaries, trend narratives, and structured hiring company info.

    Returns validated dict. Falls back to deterministic_data on failure.
    """
    user_content = (
        f"ROLE: {role}\n"
        f"LOCATION: {location}\n\n"
        f"DETERMINISTIC MARKET DATA:\n{json.dumps(deterministic_data, indent=2)}"
    )

    from app.core import llm_client
    result = llm_client.run_market_agent(
        system_prompt=_MARKET_SYSTEM_PROMPT,
        user_content=user_content,
        response_model=MarketTrendsModel,
    )

    if not result:
        logger.warning("Market agent returned no result — using deterministic fallback.")
        result = deterministic_data

    # Merge result back into a copy of deterministic_data so that we NEVER lose any fields
    # like seniority, is_live, sources, summary, etc.
    final_result = {**deterministic_data}
    if isinstance(result, dict):
        for k, v in result.items():
            if v not in (None, "", [], {}):
                final_result[k] = v
            # Ensure summary is overwritten if the LLM produced one
            if k == "summary" and v:
                final_result["summary"] = v
    else:
        logger.warning("Market agent returned non-dict result.")

    # Ensure rich negotiation tactics & emerging signals
    if not final_result.get("negotiation_tactics"):
        final_result["negotiation_tactics"] = {
            "base_salary_leverage": f"Benchmark total compensation: For {role} roles in {location}, emphasize system performance metrics to negotiate top-of-band base salary.",
            "equity_and_bonuses": "Equity & Variable leverage: Ask for performance-based milestone bonuses or early equity vesting cliffs during multi-offer negotiations.",
            "counter_offer_playbook": "Counter-offer strategy: Always anchor initial counter-offers 15-20% above the initial recruiter offer using published market salary bands."
        }
    elif isinstance(final_result.get("negotiation_tactics"), list):
        tactics_list = final_result["negotiation_tactics"]
        final_result["negotiation_tactics"] = {
            "base_salary_leverage": tactics_list[0] if len(tactics_list) > 0 else f"Negotiate base salary based on verified {role} market bands.",
            "equity_and_bonuses": tactics_list[1] if len(tactics_list) > 1 else "Target sign-on and performance bonuses.",
            "counter_offer_playbook": tactics_list[2] if len(tactics_list) > 2 else "Leverage competing opportunities strategically.",
        }

    if not final_result.get("emerging_signals"):
        final_result["emerging_signals"] = [
            {
                "domain": f"AI-Accelerated Workflows ({role})",
                "growth_factor": "+45% YoY",
                "recommended_focus": "Integrate autonomous agents and LLM tooling into daily engineering workflows."
            },
            {
                "domain": "Distributed Tracing & Observability",
                "growth_factor": "+30% YoY",
                "recommended_focus": "Master OpenTelemetry, Prometheus metrics, and sub-100ms latency tuning."
            },
            {
                "domain": "Cloud-Native Infrastructure",
                "growth_factor": "+25% YoY",
                "recommended_focus": "Own containerized deployments and automated CI/CD pipeline verification."
            }
        ]
    elif isinstance(final_result.get("emerging_signals"), list) and len(final_result["emerging_signals"]) > 0 and isinstance(final_result["emerging_signals"][0], str):
        converted = []
        for idx, sig in enumerate(final_result["emerging_signals"]):
            converted.append({
                "domain": sig.split(":")[0] if ":" in sig else f"Trend Signal {idx+1}",
                "growth_factor": "+30% YoY",
                "recommended_focus": sig.split(":")[1].strip() if ":" in sig else sig,
            })
        final_result["emerging_signals"] = converted

    return final_result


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
    try:
        check_daily_limit(current_user.id, "market")

        data = await get_market_intelligence(role, location, provider, seniority)
        # Enrich with structured negotiation tactics and emerging signals
        data = run_market_agent(role, location, data, provider)

        save_market_analysis(db, current_user.id, role, location, data)
        increment_usage(current_user.id, "market")
        log_activity(db, current_user.id, f"Researched Market for {role}", "market")

        return data
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Market trends pipeline failed")
        raise HTTPException(status_code=500, detail=f"Market error: {exc}")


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
