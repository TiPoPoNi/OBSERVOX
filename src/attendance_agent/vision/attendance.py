"""Presence attendance evaluation module.

Backward-compatibility shim re-exporting from observox.vision.presence.
"""

from __future__ import annotations

from observox.vision.presence import (
    PresenceInterval,
    ParticipantAttendanceSummary,
    SessionAttendanceSummary,
    PresenceAttendanceEngine,
)

__all__ = [
    "PresenceInterval",
    "ParticipantAttendanceSummary",
    "SessionAttendanceSummary",
    "PresenceAttendanceEngine",
]
