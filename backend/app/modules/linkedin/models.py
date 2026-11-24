"""
LinkedIn vertical slice domain models.

LinkedIn strategy data is stored on CareerAnalysis (app.models.models.CareerAnalysis)
and leverages Resume and MarketAnalysis records for contextual profile optimization.
"""
from app.models.models import CareerAnalysis, Resume, MarketAnalysis

__all__ = [
    "CareerAnalysis",
    "Resume",
    "MarketAnalysis",
]

