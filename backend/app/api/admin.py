# Re-export for backward compatibility
from app.modules.admin.router import router
from app.modules.admin.service import get_admin_metrics_data
from app.deps import verify_admin_user

__all__ = ["router", "verify_admin_user", "get_admin_metrics_data"]
