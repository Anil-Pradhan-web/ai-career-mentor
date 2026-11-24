from datetime import date, timedelta
from typing import Any, Dict, List
from sqlalchemy.orm import Session
from sqlalchemy import func
from fastapi import Request, HTTPException, status

from app.core.config import get_settings
from app.modules.auth.models import User
from app.modules.user.models import ActivityLog
from app.modules.admin.models import DailyAnalytics
from app.core.observability import (
    get_active_users_count,
    get_error_logs,
    _in_memory_metrics,
    sync_redis_to_postgres,
    redis_client,
)


def get_admin_metrics_data(db: Session) -> Dict[str, Any]:
    """Compile full real-time telemetry metrics for admin dashboard."""
    settings = get_settings()

    # Trigger a sync rollup for today's metrics
    sync_redis_to_postgres(db)

    # 0. Total registered users
    db_users_count = db.query(User).count()
    if redis_client:
        try:
            val = redis_client.get("metrics:total_users")
            redis_users_count = int(val) if val else 0
            if db_users_count > 0:
                redis_client.set("metrics:total_users", db_users_count)
                total_users = db_users_count
            else:
                total_users = max(redis_users_count, db_users_count)
        except Exception:
            total_users = db_users_count
    else:
        if db_users_count > 0:
            _in_memory_metrics["total_users"] = db_users_count
            total_users = db_users_count
        else:
            total_users = max(_in_memory_metrics.get("total_users", 0), db_users_count)

    # 1. Live active connections
    active_users = get_active_users_count()

    # 2. Sliding window latencies
    latencies = {}
    for p in ["groq", "openrouter"]:
        if redis_client:
            try:
                lats = redis_client.lrange(f"metrics:latency:{p}", 0, 49)
                latencies[p] = [float(l) for l in lats]
            except Exception:
                latencies[p] = []
        else:
            latencies[p] = _in_memory_metrics.get("latencies", {}).get(p, [])

    # 3. Rolling error logs
    error_logs = get_error_logs()

    # 4. Historical daily analytics (last 7 days)
    history = db.query(DailyAnalytics).order_by(DailyAnalytics.date.desc()).limit(7).all()

    # 5. Totals across all users
    total_resumes = db.query(ActivityLog).filter(ActivityLog.feature == "resume").count()
    total_interviews = db.query(ActivityLog).filter(ActivityLog.feature == "interview").count()
    total_roadmaps = db.query(ActivityLog).filter(ActivityLog.feature == "roadmap").count()
    total_linkedin = db.query(ActivityLog).filter(ActivityLog.feature == "linkedin").count()
    total_market = db.query(ActivityLog).filter(ActivityLog.feature == "market").count()
    total_career_analyses = db.query(ActivityLog).filter(ActivityLog.feature == "full_analysis").count()

    # 6. Fetch all-time total LLM costs
    total_costs = db.query(
        func.sum(DailyAnalytics.groq_cost),
        func.sum(DailyAnalytics.openrouter_cost),
    ).first()

    db_groq_cost = float(total_costs[0] or 0.0) if total_costs else 0.0
    db_openrouter_cost = float(total_costs[1] or 0.0) if total_costs else 0.0
    all_time_cost = round(db_groq_cost + db_openrouter_cost, 4)

    # Format chart data
    chart_data = []
    for h in reversed(history):
        chart_data.append({
            "date": h.date.strftime("%b %d"),
            "requests": h.total_requests,
            "tokens": h.total_tokens,
            "cost": round(h.estimated_cost, 4),
            "fallbacks": h.fallback_count,
            "errors": h.error_count,
            "groq_cost": round(getattr(h, "groq_cost", 0.0) or 0.0, 4),
            "openrouter_cost": round(getattr(h, "openrouter_cost", 0.0) or 0.0, 4),
        })

    active_websockets_count = (
        int(redis_client.get("metrics:active_websockets") or 0)
        if redis_client
        else _in_memory_metrics.get("active_websockets", 0)
    )

    return {
        "active_users": active_users,
        "total_users": total_users,
        "active_websockets": active_websockets_count,
        "latencies": latencies,
        "error_logs": error_logs,
        "historical_chart": chart_data,
        "settings": {
            "llm_provider": settings.LLM_PROVIDER,
            "active_model": settings.active_model,
            "sentry_enabled": bool(settings.SENTRY_DSN),
            "environment": settings.APP_ENV,
        },
        "system_totals": {
            "total_resumes": total_resumes,
            "total_interviews": total_interviews,
            "total_roadmaps": total_roadmaps,
            "total_linkedin": total_linkedin,
            "total_market": total_market,
            "total_career_analyses": total_career_analyses,
        },
        "totals": {
            "resume": total_resumes,
            "interview": total_interviews,
            "roadmap": total_roadmaps,
            "linkedin": total_linkedin,
            "market": total_market,
            "groq_cost": round(db_groq_cost, 4),
            "openrouter_cost": round(db_openrouter_cost, 4),
            "all_time_cost": all_time_cost,
        },
    }

