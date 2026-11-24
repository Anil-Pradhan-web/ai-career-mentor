"""
Roadmap vertical slice module.
"""
from app.modules.roadmap.router import router
from app.modules.roadmap.models import CareerRoadmap

__all__ = [
    "router",
    "CareerRoadmap",
]
