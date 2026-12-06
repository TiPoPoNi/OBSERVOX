"""Authentication and user management schemas."""

from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, Field


class UserRegisterIn(BaseModel):
    """User account registration payload."""

    username: str = Field(min_length=3, max_length=50, pattern="^[a-zA-Z0-9_.-]+$")
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", description="Valid email address")
    password: str = Field(min_length=8, max_length=128)
    full_name: Optional[str] = Field(default=None, max_length=150)
    role: str = Field(default="instructor", pattern="^(admin|instructor|auditor)$")


class UserLoginIn(BaseModel):
    """User login credential payload."""

    username: str
    password: str


class TokenOut(BaseModel):
    """Bearer access token response."""

    access_token: str
    token_type: str = "bearer"
    expires_in_seconds: int
    user_id: str
    username: str
    role: str


class UserOut(BaseModel):
    """Public user profile model."""

    id: str
    username: str
    email: str
    full_name: Optional[str] = None
    role: str
    is_active: bool
    created_at: str
