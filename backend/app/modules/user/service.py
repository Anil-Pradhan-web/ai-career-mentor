from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
import json
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.modules.auth.models import User
from app.modules.user.models import ActivityLog
from app.core.rate_limit import (
    get_usage,
    is_gap_blocked,
    get_gap_block_remaining_seconds,
    DAILY_LIMITS,
    GAP_BLOCK_DAYS,
)


def log_activity(db: Session, user_id: str, action: str, feature: str) -> ActivityLog:
    """Log an activity event for the given user."""
    log = ActivityLog(user_id=user_id, action=action, feature=feature)
    db.add(log)
    db.commit()
    db.refresh(log)
    return log


def get_user_dashboard_stats(current_user: User, db: Session) -> Dict[str, Any]:
    """Calculate and return full dashboard stats for current user."""
    from app.models.models import Resume, CareerRoadmap, InterviewSession
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    def iso_z(dt: Optional[datetime]) -> Optional[str]:
        if not dt:
            return None
        if dt.tzinfo:
            dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
        return f"{dt.isoformat()}Z"

    # 1. Last Resume Analysis
    resumes = (
        db.query(Resume)
        .filter(Resume.user_id == current_user.id, Resume.parsed_content != None)
        .order_by(Resume.uploaded_at.desc())
        .all()
    )
    last_resume = resumes[0] if resumes else None
    resume_analysis = last_resume.parsed_content if last_resume else None

    # Full career analysis logs
    career_logs = (
        db.query(ActivityLog)
        .filter(ActivityLog.user_id == current_user.id, ActivityLog.feature == "full_analysis")
        .order_by(ActivityLog.created_at.desc())
        .all()
    )
    analysis_history = [
        {"created_at": iso_z(log.created_at), "action": log.action}
        for log in career_logs
    ]

    # 2. Roadmaps
    roadmaps = (
        db.query(CareerRoadmap)
        .filter(CareerRoadmap.user_id == current_user.id)
        .order_by(CareerRoadmap.created_at.desc())
        .all()
    )
    roadmap_history = [
        {
            "id": r.id,
            "target_role": r.target_role,
            "weeks": json.loads(r.steps) if isinstance(r.steps, str) else r.steps,
            "created_at": iso_z(r.created_at),
        }
        for r in roadmaps
    ]

    # 2.5 Interviews
    interviews = (
        db.query(InterviewSession)
        .filter(InterviewSession.user_id == current_user.id)
        .order_by(InterviewSession.created_at.desc())
        .all()
    )
    interview_history = [
        {
            "score": i.score,
            "created_at": iso_z(i.completed_at or i.created_at),
        }
        for i in interviews
        if i.score is not None
    ]

    # 3. Usage & Gap locks
    usage_today = {}
    for feature in DAILY_LIMITS.keys():
        usage_today[feature] = get_usage(current_user.id, feature)

    rate_limit_today_sum = sum(usage_today.values())
    career_report_depth_today = 100 if usage_today.get("full_analysis", 0) > 0 else 0

    for f in GAP_BLOCK_DAYS.keys():
        if is_gap_blocked(current_user.id, f):
            usage_today[f] = DAILY_LIMITS.get(f, 1)

    gap_blocks = {}
    for f in GAP_BLOCK_DAYS.keys():
        remaining = get_gap_block_remaining_seconds(current_user.id, f)
        if remaining is not None:
            gap_blocks[f] = remaining

    # 3. Weekly activity (last 7 days)
    seven_days_ago = today_start - timedelta(days=6)
    weekly_logs = (
        db.query(
            func.date(ActivityLog.created_at).label("day"),
            func.count(ActivityLog.id),
        )
        .filter(
            ActivityLog.user_id == current_user.id,
            ActivityLog.created_at >= seven_days_ago,
        )
        .group_by(func.date(ActivityLog.created_at))
        .all()
    )

    weekly_activity = []
    for i in range(7):
        d = seven_days_ago + timedelta(days=i)
        date_str = d.strftime("%Y-%m-%d")
        day_name = d.strftime("%a")
        count = next((cnt for log_date, cnt in weekly_logs if str(log_date) == date_str), 0)
        weekly_activity.append({"day": day_name, "actions": count})

    db_today_count = int(weekly_activity[-1]["actions"]) if weekly_activity else 0
    today_action_count = max(db_today_count, rate_limit_today_sum)

    # 3.5 Monthly activity (last 4 weeks)
    four_weeks_ago = today_start - timedelta(days=27)
    monthly_logs = (
        db.query(
            func.date(ActivityLog.created_at).label("day"),
            func.count(ActivityLog.id),
        )
        .filter(
            ActivityLog.user_id == current_user.id,
            ActivityLog.created_at >= four_weeks_ago,
        )
        .group_by(func.date(ActivityLog.created_at))
        .all()
    )

    monthly_activity = []
    for week_idx in range(4):
        week_start = four_weeks_ago + timedelta(days=week_idx * 7)
        week_end = week_start + timedelta(days=6)
        week_label = f"W{week_idx + 1}"
        week_count = sum(
            cnt
            for log_date, cnt in monthly_logs
            if str(week_start.date()) <= str(log_date) <= str(week_end.date())
        )
        monthly_activity.append({"week": week_label, "actions": week_count})

    # 4. Recent logs
    recent_logs = (
        db.query(ActivityLog)
        .filter(ActivityLog.user_id == current_user.id)
        .order_by(ActivityLog.created_at.desc())
        .limit(5)
        .all()
    )
    color_map = {
        "resume": "#818cf8",
        "roadmap": "#34d399",
        "interview": "#f59e0b",
        "linkedin": "#a78bfa",
        "full_analysis": "#06b6d4",
    }
    activity_log = [
        {
            "label": log.action,
            "time": iso_z(log.created_at) or "",
            "color": color_map.get(log.feature, "#818cf8"),
        }
        for log in recent_logs
    ]

    # 5. Streak calculation
    active_dates = (
        db.query(func.date(ActivityLog.created_at))
        .filter(ActivityLog.user_id == current_user.id)
        .distinct()
        .all()
    )
    active_date_strs = {str(d[0]) for d in active_dates if d[0]}

    streak = 0
    check_date = now.date()
    if check_date.isoformat() in active_date_strs:
        streak += 1
        check_date -= timedelta(days=1)
    elif (check_date - timedelta(days=1)).isoformat() in active_date_strs:
        check_date -= timedelta(days=1)
    else:
        check_date = None

    while check_date and check_date.isoformat() in active_date_strs:
        streak += 1
        check_date -= timedelta(days=1)

    return {
        "lastResumeAnalysis": resume_analysis,
        "usageToday": usage_today,
        "dailyLimits": DAILY_LIMITS,
        "gapBlockDays": GAP_BLOCK_DAYS,
        "gapBlocks": gap_blocks,
        "weeklyActivity": weekly_activity,
        "monthlyActivity": monthly_activity,
        "activityLog": activity_log,
        "roadmapHistory": roadmap_history,
        "interviewHistory": interview_history,
        "analysisHistory": analysis_history,
        "todayActionCount": today_action_count,
        "careerReportDepthToday": career_report_depth_today,
        "streak": streak,
    }
