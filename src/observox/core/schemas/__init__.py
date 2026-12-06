"""Core canonical domain schemas and data contracts."""

from observox.core.schemas.attendance import (
    AttendanceRecord,
    AttendanceStatus,
    ParticipantAttendanceSummary,
    PresenceInterval,
    SessionAttendanceSummary,
)
from observox.core.schemas.audio import (
    AudioAnalysisReport,
    AudioMetric,
    NoiseLevel,
    WindowAudioMetric,
)
from observox.core.schemas.fusion import (
    FusionMetric,
    SessionActivityReport,
    SynchronizedWindow,
    WindowActivityScore,
)
from observox.core.schemas.recommendation import (
    PRIORITY_RANK,
    Recommendation,
    RecommendationPriority,
)
from observox.core.schemas.session import (
    Participant,
    Session,
    SessionStatus,
)
from observox.core.schemas.vision import (
    FaceBoundingBox,
    RawDetection,
    TrackedParticipant,
    TrackingEvent,
    TrackingFrameResult,
)

__all__ = [
    "AttendanceRecord",
    "AttendanceStatus",
    "AudioAnalysisReport",
    "AudioMetric",
    "FaceBoundingBox",
    "FusionMetric",
    "NoiseLevel",
    "Participant",
    "ParticipantAttendanceSummary",
    "PresenceInterval",
    "PRIORITY_RANK",
    "RawDetection",
    "Recommendation",
    "RecommendationPriority",
    "Session",
    "SessionActivityReport",
    "SessionAttendanceSummary",
    "SessionStatus",
    "SynchronizedWindow",
    "TrackedParticipant",
    "TrackingEvent",
    "TrackingFrameResult",
    "WindowActivityScore",
    "WindowAudioMetric",
]

