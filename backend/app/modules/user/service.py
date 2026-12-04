from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional
import json
from sqlalchemy.orm import Session

from app.core.config import settings
from app.modules.auth.models import User
from app.modules.user.models import ActivityLog
from app.core.rate_limit import (
    get_usage,
    get_gap_block_remaining_seconds,
    DAILY_LIMITS,
    GAP_BLOCK_DAYS,
)


def _to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _is_quota_activity(action: Optional[str]) -> bool:
    return not (action or "").strip().endswith("(Fallback)")


def log_activity(db: Session, user_id: str, action: str, feature: str) -> ActivityLog:
    """Log an activity event for the given user."""
    log = ActivityLog(user_id=user_id, action=action, feature=feature)
    db.add(log)
    db.commit()
    db.refresh(log)
    return log


def get_user_dashboard_stats(
    current_user: User,
    db: Session,
    tz_offset: int = 0,
) -> Dict[str, Any]:
    """Calculate and return full dashboard stats for current user."""
    from app.models.models import Resume, CareerRoadmap, InterviewSession

    now = datetime.now(timezone.utc)
    utc_today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    tz_delta = timedelta(minutes=tz_offset)
    local_today = (now - tz_delta).date()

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

    # 3. Single-pass ActivityLog aggregation for quotas, cooldowns, charts, and streak
    all_logs = (
        db.query(ActivityLog.feature, ActivityLog.action, ActivityLog.created_at)
        .filter(ActivityLog.user_id == current_user.id)
        .order_by(ActivityLog.created_at.desc())
        .all()
    )

    daily_counts: Counter = Counter()
    utc_today_feature_counts: Counter = Counter()
    latest_quota_log_by_feature: Dict[str, datetime] = {}

    for feature, action, created_at in all_logs:
        if not created_at:
            continue
        created_utc = _to_utc(created_at)
        local_date = (created_utc - tz_delta).date()
        daily_counts[local_date] += 1

        if _is_quota_activity(action):
            if created_utc >= utc_today_start:
                utc_today_feature_counts[feature] += 1
            if feature and feature not in latest_quota_log_by_feature:
                latest_quota_log_by_feature[feature] = created_utc

    usage_today = {}
    for feature in DAILY_LIMITS.keys():
        usage_today[feature] = max(
            get_usage(current_user.id, feature),
            utc_today_feature_counts.get(feature, 0),
        )

    raw_today_usage_sum = sum(usage_today.values())
    career_report_depth_today = 100 if usage_today.get("full_analysis", 0) > 0 else 0

    gap_blocks: Dict[str, int] = {}
    for f, block_days in GAP_BLOCK_DAYS.items():
        remaining = get_gap_block_remaining_seconds(current_user.id, f)
        if remaining is None and f in latest_quota_log_by_feature:
            expires_at = latest_quota_log_by_feature[f] + timedelta(days=block_days)
            db_remaining = int((expires_at - now).total_seconds())
            if db_remaining > 0:
                remaining = db_remaining

        if remaining is not None and remaining > 0:
            gap_blocks[f] = remaining
            usage_today[f] = max(usage_today.get(f, 0), DAILY_LIMITS.get(f, 1))

    # 3.5 Weekly & Monthly activity in requested timezone
    weekly_start = local_today - timedelta(days=6)
    weekly_activity = []
    for i in range(7):
        d = weekly_start + timedelta(days=i)
        weekly_activity.append({"day": d.strftime("%a"), "actions": daily_counts.get(d, 0)})

    db_today_count = daily_counts.get(local_today, 0)
    today_action_count = max(db_today_count, raw_today_usage_sum)

    four_weeks_start = local_today - timedelta(days=27)
    monthly_activity = []
    for week_idx in range(4):
        w_start = four_weeks_start + timedelta(days=week_idx * 7)
        w_end = w_start + timedelta(days=6)
        week_count = sum(
            cnt
            for d, cnt in daily_counts.items()
            if w_start <= d <= w_end
        )
        monthly_activity.append({"week": f"W{week_idx + 1}", "actions": week_count})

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
        "market": "#10b981",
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
    streak = 0
    check_date = local_today
    if check_date in daily_counts:
        streak += 1
        check_date -= timedelta(days=1)
    elif (check_date - timedelta(days=1)) in daily_counts:
        check_date -= timedelta(days=1)
    else:
        check_date = None

    while check_date and check_date in daily_counts:
        streak += 1
        check_date -= timedelta(days=1)

    return {
        "lastResumeAnalysis": resume_analysis,
        "lastResumeFilename": last_resume.filename if last_resume else None,
        "lastResumeUploadedAt": iso_z(last_resume.uploaded_at) if last_resume else None,
        "usageToday": usage_today,
        "dailyLimits": DAILY_LIMITS,
        "gapBlockDays": GAP_BLOCK_DAYS,
        "gapBlocks": gap_blocks,
        "rateLimitBypassed": bool(settings.DEBUG),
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
