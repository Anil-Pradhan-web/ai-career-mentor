# Re-export for backward compatibility
from app.modules.user.router import router, get_user_stats
from app.modules.user.models import ActivityLog
from app.modules.user.service import log_activity, get_user_dashboard_stats

__all__ = ["router", "ActivityLog", "log_activity", "get_user_stats", "get_user_dashboard_stats"]
