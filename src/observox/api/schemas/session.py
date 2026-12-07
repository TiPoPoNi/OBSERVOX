"""Session domain request and response schemas."""

from __future__ import annotations

from typing import Any, Dict, Optional
from pydantic import BaseModel, Field


class SessionCreateIn(BaseModel):
    """Payload to create a new classroom observation session."""

    title: str = Field(min_length=1, max_length=200, description="Session title or lecture topic", examples=["CS101 Intro to Algorithms"])
    session_type: str = Field(
        default="lecture",
        description="Session activity type: 'lecture', 'interactive_seminar', 'lab_workshop', or 'quiet_study_or_exam'",
        examples=["lecture"],
    )
    session_id: Optional[str] = Field(default=None, description="Optional custom session ID; auto-generated if omitted")
    owner_id: Optional[str] = Field(default="guest_instructor", description="Instructor or user ID owning this session")
    settings: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Session-specific runtime configuration overrides")


class SessionUpdateStatusIn(BaseModel):
    """Payload to transition session lifecycle status."""

    status: str = Field(
        description="New session status",
        pattern="^(created|active|paused|completed|failed)$",
        examples=["paused"],
    )
    duration_seconds: Optional[float] = Field(default=None, ge=0.0, description="Optional elapsed duration update")


class SessionCloseIn(BaseModel):
    """Payload to safely close and finalize a session."""

    end_time: Optional[str] = Field(default=None, description="Optional ISO-8601 end timestamp; defaults to now")
    duration_seconds: Optional[float] = Field(default=None, ge=0.0, description="Optional manual duration override")
    notes: Optional[str] = Field(default=None, description="Optional instructor session closure notes")


class SessionOut(BaseModel):
    """Complete session representation."""

    id: str
    session_id: str
    title: str
    session_type: str = "lecture"
    owner_id: str = "guest_instructor"
    status: str
    start_time: str
    end_time: Optional[str] = None
    duration_seconds: float = 0.0
    settings: Dict[str, Any] = Field(default_factory=dict)
    created_at: str
    updated_at: str

