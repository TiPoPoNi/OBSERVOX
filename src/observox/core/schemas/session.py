"""Session and participant data schemas."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum
from typing import Any, Dict, Optional


class SessionStatus(str, Enum):
    """Lifecycle status of an observation session."""

    CREATED = "created"
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    ABORTED = "aborted"


@dataclass
class Session:
    """Classroom observation session domain model."""

    id: str
    title: str
    start_time: str
    end_time: Optional[str] = None
    duration_seconds: float = 0.0
    status: str = SessionStatus.CREATED.value
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert session object to dictionary."""
        return asdict(self)


@dataclass
class Participant:
    """Participant mapping an anonymous track ID to optional roster information."""

    id: int
    session_id: str
    track_id: int
    roster_name: Optional[str] = None
    student_id: Optional[str] = None
    notes: Optional[str] = None
    created_at: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert participant object to dictionary."""
        return asdict(self)

