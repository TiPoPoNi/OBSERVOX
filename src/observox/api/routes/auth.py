"""Authentication endpoints for user registration, token generation, and profile retrieval."""

from __future__ import annotations

from typing import Any, Dict
from fastapi import APIRouter, Depends, Request

from observox.api.dependencies import get_current_user, get_db
from observox.api.schemas.auth import TokenOut, UserLoginIn, UserOut, UserRegisterIn
from observox.api.schemas.common import APIResponse
from observox.auth.security import create_access_token, hash_password, verify_password
from observox.config.settings import get_config
from observox.core.exceptions.base import AuthenticationError, ConflictError
from observox.database.repository import DatabaseManager

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication & Access"])


@router.post("/register", response_model=APIResponse[UserOut], status_code=201)
def register_user(
    payload: UserRegisterIn,
    request: Request,
    db: DatabaseManager = Depends(get_db),
) -> APIResponse[UserOut]:
    """Register a new user account."""
    if db.users.get_by_username(payload.username):
        raise ConflictError(f"Username '{payload.username}' is already registered.")
    if db.users.get_by_email(str(payload.email)):
        raise ConflictError(f"Email '{payload.email}' is already registered.")

    pw_hash = hash_password(payload.password)
    user = db.users.create_user(
        username=payload.username,
        email=str(payload.email),
        password_hash=pw_hash,
        full_name=payload.full_name,
        role=payload.role,
    )

    db.audit.log_event(
        event_type="user_registered",
        entity_type="user",
        entity_id=user["id"],
        actor_id=user["id"],
        action="register",
        details={"username": payload.username, "role": payload.role},
    )

    return APIResponse(
        status="success",
        data=UserOut(**user),
        correlation_id=getattr(request.state, "correlation_id", None),
    )


@router.post("/login", response_model=APIResponse[TokenOut])
def login_user(
    payload: UserLoginIn,
    request: Request,
    db: DatabaseManager = Depends(get_db),
) -> APIResponse[TokenOut]:
    """Authenticate with username/password to receive a Bearer token."""
    cfg = get_config()
    user = db.users.get_by_username(payload.username)
    if not user or not verify_password(payload.password, user["password_hash"]):
        raise AuthenticationError("Invalid username or password.")
    if not user.get("is_active"):
        raise AuthenticationError("User account has been deactivated.")

    expires_minutes = cfg.auth.token_expire_minutes
    token_str = create_access_token(
        data={
            "sub": user["id"],
            "username": user["username"],
            "role": user["role"],
        },
        secret_key=cfg.auth.secret_key,
        expires_minutes=expires_minutes,
    )

    db.audit.log_event(
        event_type="user_login",
        entity_type="user",
        entity_id=user["id"],
        actor_id=user["id"],
        action="login",
        details={"username": user["username"]},
    )

    token_data = TokenOut(
        access_token=token_str,
        token_type="bearer",  # noqa: S106
        expires_in_seconds=expires_minutes * 60,
        user_id=user["id"],
        username=user["username"],
        role=user["role"],
    )

    return APIResponse(
        status="success",
        data=token_data,
        correlation_id=getattr(request.state, "correlation_id", None),
    )


@router.get("/me", response_model=APIResponse[UserOut])
def get_current_user_profile(
    request: Request,
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> APIResponse[UserOut]:
    """Retrieve profile of currently authenticated user."""
    return APIResponse(
        status="success",
        data=UserOut(
            id=current_user.get("id", "guest"),
            username=current_user.get("username", "guest"),
            email=current_user.get("email", "guest@observox.local"),
            full_name=current_user.get("full_name"),
            role=current_user.get("role", "admin"),
            is_active=bool(current_user.get("is_active", True)),
            created_at=current_user.get("created_at", ""),
        ),
        correlation_id=getattr(request.state, "correlation_id", None),
    )

