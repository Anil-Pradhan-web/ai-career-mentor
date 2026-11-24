"""
Market API & Agent Logic — Re-export shim for backward compatibility.

All core logic and routing have migrated to app.modules.market.
This shim re-exports all symbols to guarantee zero breakage for legacy consumers.
"""
from app.modules.market.router import (
    router,
    get_market_config,
    get_market_history,
    get_market_trends,
    delete_market_analysis,
)
from app.modules.market.models import MarketAnalysis
from app.modules.market.schemas import MarketTrendsModel
from app.modules.market.service import (
    _MARKET_SYSTEM_PROMPT,
    run_market_agent,
    get_config,
    get_trends,
    get_history,
    delete_analysis,
    CITY_TO_COUNTRY,
    EXPERIENCE_MULTIPLIERS,
    save_market_analysis,
    get_market_intelligence,
)
from app.models.models import User

__all__ = [
    "router",
    "MarketAnalysis",
    "MarketTrendsModel",
    "User",
    "_MARKET_SYSTEM_PROMPT",
    "run_market_agent",
    "get_config",
    "get_trends",
    "get_history",
    "delete_analysis",
    "get_market_config",
    "get_market_history",
    "get_market_trends",
    "delete_market_analysis",
    "CITY_TO_COUNTRY",
    "EXPERIENCE_MULTIPLIERS",
    "save_market_analysis",
    "get_market_intelligence",
]
