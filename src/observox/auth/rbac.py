"""Role-Based Access Control (RBAC) declarations and verification helpers."""

from __future__ import annotations

from enum import Enum
from typing import List, Set


class UserRole(str, Enum):
    """User authorization roles."""

    ADMIN = "admin"
    INSTRUCTOR = "instructor"
    AUDITOR = "auditor"


# Role permissions hierarchy
ROLE_PERMISSIONS: dict[str, Set[str]] = {
    UserRole.ADMIN.value: {
        "session:create",
        "session:read",
        "session:update",
        "session:close",
        "attendance:read",
        "attendance:write",
        "analytics:read",
        "reports:read",
        "recommendations:read",
        "recommendations:feedback",
        "audit:read",
        "users:manage",
        "models:manage",
    },
    UserRole.INSTRUCTOR.value: {
        "session:create",
        "session:read",
        "session:update",
        "session:close",
        "attendance:read",
        "attendance:write",
        "analytics:read",
        "reports:read",
        "recommendations:read",
        "recommendations:feedback",
    },
    UserRole.AUDITOR.value: {
        "session:read",
        "attendance:read",
        "analytics:read",
        "reports:read",
        "recommendations:read",
        "audit:read",
    },
}


def has_permission(user_role: str, required_permission: str) -> bool:
    """Check if a given role has the requested permission."""
    permissions = ROLE_PERMISSIONS.get(user_role, set())
    return required_permission in permissions


def has_any_role(user_role: str, allowed_roles: List[str]) -> bool:
    """Check if a user's role is within allowed roles."""
    if user_role == UserRole.ADMIN.value:
        return True
    return user_role in allowed_roles

