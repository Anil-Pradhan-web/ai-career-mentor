from typing import Any, Dict, List, Optional
from pydantic import BaseModel


class UserProfileResponse(BaseModel):
    id: str
    name: str
    email: str
    created_at: str


class UserStatsResponse(BaseModel):
    user: Dict[str, Any]
    lastResume: Optional[Dict[str, Any]] = None
    analysisHistory: List[Dict[str, Any]] = []
    roadmapHistory: List[Dict[str, Any]] = []
    interviewHistory: List[Dict[str, Any]] = []
    usageToday: Dict[str, int] = {}
    dailyLimits: Dict[str, int] = {}
    gapBlocks: Dict[str, int] = {}
    todayActionCount: int = 0
    streak: int = 0
    weeklyActivity: List[Dict[str, Any]] = []
    monthlyActivity: List[Dict[str, Any]] = []
    activityLog: List[Dict[str, Any]] = []

