"""Domain events for decoupled observer workflows."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict


@dataclass(frozen=True)
class DomainEvent:
    """Base immutable domain event."""

    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


@dataclass(frozen=True)
class SessionStateChanged(DomainEvent):
    """Event emitted when a session changes lifecycle status."""

    session_id: str = ""
    old_status: str = ""
    new_status: str = ""
    duration_seconds: float = 0.0


@dataclass(frozen=True)
class TrackingBatchRecorded(DomainEvent):
    """Event emitted when a batch of frame tracking events is written."""

    session_id: str = ""
    event_count: int = 0


@dataclass(frozen=True)
class RecommendationGenerated(DomainEvent):
    """Event emitted when a pedagogical recommendation is triggered."""

    session_id: str = ""
    recommendation_id: str = ""
    rule_source: str = ""
    priority: str = ""
    condition: str = ""

