"""Data models and domain entities.

Backward-compatibility shim re-exporting domain schemas from observox.core.schemas.
"""

from __future__ import annotations

from observox.core.schemas.session import SessionStatus, Session, Participant
from observox.core.schemas.attendance import AttendanceStatus, AttendanceRecord
from observox.core.schemas.audio import NoiseLevel, AudioMetric
from observox.core.schemas.vision import TrackingEvent
from observox.core.schemas.fusion import FusionMetric
from observox.core.schemas.recommendation import Recommendation, RecommendationPriority

__all__ = [
    "SessionStatus",
    "AttendanceStatus",
    "NoiseLevel",
    "Session",
    "Participant",
    "AttendanceRecord",
    "TrackingEvent",
    "AudioMetric",
    "FusionMetric",
    "Recommendation",
    "RecommendationPriority",
]
