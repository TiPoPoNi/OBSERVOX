"""FastAPI Dependency Injection Providers."""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional
from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from observox.auth.rbac import UserRole, has_any_role
from observox.auth.security import decode_access_token
from observox.config.settings import get_config
from observox.core.exceptions.base import AuthenticationError, AuthorizationError
from observox.database.repository import DatabaseManager
from observox.services.export_service import ExportService

bearer_scheme = HTTPBearer(auto_error=False)


def get_db(request: Request) -> DatabaseManager:
    """Retrieve the application DatabaseManager instance from app state."""
    db: Optional[DatabaseManager] = getattr(request.app.state, "db", None)
    if db is None:
        cfg = get_config()
        db = DatabaseManager(cfg.storage.database_path)
        request.app.state.db = db
    return db


def get_export_service(db: DatabaseManager = Depends(get_db)) -> ExportService:
    """Provide an ExportService instance backed by the current database."""
    return ExportService(db)


def get_current_user(
    request: Request,
    auth_header: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: DatabaseManager = Depends(get_db),
) -> Dict[str, Any]:
    """Resolve current user with graceful single-user / demo mode fallback."""
    cfg = get_config()

    # 1. If token provided in Authorization header, validate it
    if auth_header and auth_header.credentials:
        try:
            payload = decode_access_token(auth_header.credentials, secret_key=cfg.auth.secret_key)
            user_id = payload.get("sub") or payload.get("user_id")
            if not user_id:
                raise AuthenticationError("Token payload missing subject identifier.")
            user = db.users.get_by_id(user_id)
            if not user or not user.get("is_active"):
                raise AuthenticationError("User account inactive or does not exist.")
            return user
        except Exception as exc:
            raise AuthenticationError(f"Invalid authentication token: {exc}")

    # 2. If Auth is disabled (demo/single-user Streamlit mode), return default Guest Instructor
    if not cfg.auth.enabled:
        return {
            "id": "guest_instructor",
            "username": "guest_instructor",
            "email": "instructor@observox.local",
            "full_name": "Classroom Instructor (Demo Mode)",
            "role": UserRole.ADMIN.value,
            "is_active": True,
        }

    # 3. If Auth is enabled and no token supplied, raise 401
    raise AuthenticationError("Missing Bearer authentication token.")


def require_roles(allowed_roles: List[str]) -> Callable:
    """Dependency factory enforcing Role-Based Access Control."""

    def role_checker(current_user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
        role = current_user.get("role", "instructor")
        if not has_any_role(role, allowed_roles):
            raise AuthorizationError(
                f"Role '{role}' is unauthorized. Required one of: {allowed_roles}"
            )
        return current_user

    return role_checker

