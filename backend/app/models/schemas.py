"""
Shared Pydantic schemas used across domain modules.
"""
from typing import Any, List, Optional

from pydantic import BaseModel


# ── Roadmap ───────────────────────────────────────────────────────────────────
class RoadmapRequest(BaseModel):
    target_role: str
    skill_gaps: List[str]
    provider: Optional[str] = None
    experience_level: Optional[str] = "intermediate"
    learning_style: Optional[str] = "balanced"


class RoadmapWeek(BaseModel):
    week: int
    topic: str
    skill_gap_addressed: Optional[str] = None
    estimated_hours: int
    mini_project: str
    prerequisites: List[str] = []
    success_criteria: Optional[str] = None
    why_it_matters: Optional[str] = None
    youtube_resources: List[str] = []
    article_resources: List[str] = []
    github_resources: List[str] = []
    official_docs: List[str] = []
    practice_resources: List[str] = []
    explore_more_questions: List[str] = []
    completed: Optional[bool] = False


class RoadmapResponse(BaseModel):
    id: Optional[str] = None
    target_role: str
    weeks: List[RoadmapWeek]



# ── Market ────────────────────────────────────────────────────────────────────
class MarketTrendsResponse(BaseModel):
    role: str
    location: str
    seniority: Optional[str] = None
    market_trend: str
    salary_range: Any
    hiring_volume: Optional[str] = "Active market"
    top_skills_freq: Optional[List[dict]] = []
    hiring_companies: Optional[List[dict]] = []
    summary: Optional[str] = None
    sources: Optional[List[str]] = []
    provider: Optional[str] = "groq"
    is_live: Optional[bool] = True
    negotiation_tactics: Optional[Any] = None
    emerging_signals: Optional[Any] = None


# ── LinkedIn Optimizer (Day 12) ─────────────────────────────────────────────
class LinkedInStrategyResponse(BaseModel):
    headlines: List[str]
    about_section: str
    demanding_skills: List[str]
    certifications: List[str]
