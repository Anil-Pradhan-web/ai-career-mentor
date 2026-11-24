"""
LinkedIn API & Agent Logic — Backward compatibility shim.

All core logic and routing have migrated to app.modules.linkedin.
This shim re-exports all symbols to guarantee zero breakage for legacy consumers.
"""
from app.modules.linkedin.router import (
    router,
    optimize_linkedin,
)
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
from app.core.database import get_db
from app.api.deps import get_current_user
from app.core.rate_limit import check_daily_limit, increment_usage
from app.core.activity import log_activity
from app.models.models import Resume, MarketAnalysis

__all__ = [
    "router",
    "optimize_linkedin",
    "LinkedInOptimizeRequest",
    "LinkedInOptimizeResponse",
    "LinkedInStrategyModel",
    "LinkedInStrategyResponse",
    "_LINKEDIN_SYSTEM_PROMPT",
    "_get_fallback_linkedin_strategy",
    "run_linkedin_agent",
    "optimize_linkedin_profile",
    "check_daily_limit",
    "increment_usage",
    "log_activity",
    "get_db",
    "get_current_user",
    "Resume",
    "MarketAnalysis",
]
