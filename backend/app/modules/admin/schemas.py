from typing import Any, Dict, List, Optional
from pydantic import BaseModel


class ErrorLog(BaseModel):
    timestamp: str
    message: str
    traceback: str


class HistoricalData(BaseModel):
    date: str
    requests: int
    tokens: int
    cost: float
    fallbacks: int
    errors: int
    groq_cost: Optional[float] = 0.0
    openrouter_cost: Optional[float] = 0.0


class AdminMetricsResponse(BaseModel):
    active_users: int
    total_users: int
    active_websockets: int
    latencies: Dict[str, List[float]]
    error_logs: List[Dict[str, Any]]
    historical_chart: List[Dict[str, Any]]
    settings: Dict[str, Any]
    system_totals: Dict[str, int]
    totals: Dict[str, Any]

