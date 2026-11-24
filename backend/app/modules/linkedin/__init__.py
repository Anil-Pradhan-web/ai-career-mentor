"""
LinkedIn vertical slice module.
"""
from app.modules.linkedin.router import router, optimize_linkedin
from app.modules.linkedin.models import CareerAnalysis, Resume, MarketAnalysis
from app.modules.linkedin.schemas import (
    LinkedInOptimizeRequest,
    LinkedInOptimizeResponse,
    LinkedInStrategyModel,
    LinkedInStrategyResponse,
)
from app.modules.linkedin.service import (
    _LINKEDIN_SYSTEM_PROMPT,
    _get_fallback_linkedin_strategy,
    run_linkedin_agent,
    optimize_linkedin_profile,
)

__all__ = [
    "router",
    "optimize_linkedin",
    "CareerAnalysis",
    "Resume",
    "MarketAnalysis",
    "LinkedInOptimizeRequest",
    "LinkedInOptimizeResponse",
    "LinkedInStrategyModel",
    "LinkedInStrategyResponse",
    "_LINKEDIN_SYSTEM_PROMPT",
    "_get_fallback_linkedin_strategy",
    "run_linkedin_agent",
    "optimize_linkedin_profile",
]
