"""
Re-export canonical dependencies from app.deps for backward compatibility.
"""

from app.deps import (
    get_db,
    get_settings,
    oauth2_scheme,
    get_current_user,
    verify_admin_user,
)

__all__ = [
    "get_db",
    "get_settings",
    "oauth2_scheme",
    "get_current_user",
    "verify_admin_user",
]
