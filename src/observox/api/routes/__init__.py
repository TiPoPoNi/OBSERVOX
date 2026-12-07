"""FastAPI Routes module."""

from observox.api.routes.analytics import router as analytics_router
from observox.api.routes.attendance import router as attendance_router
from observox.api.routes.audit import router as audit_router
from observox.api.routes.auth import router as auth_router
from observox.api.routes.health import router as health_router
from observox.api.routes.recommendations import router as recommendations_router
from observox.api.routes.reports import router as reports_router
from observox.api.routes.sessions import router as sessions_router

__all__ = [
    "health_router",
    "sessions_router",
    "attendance_router",
    "analytics_router",
    "reports_router",
    "recommendations_router",
    "auth_router",
    "audit_router",
]

