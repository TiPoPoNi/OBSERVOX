"""Attendance and presence intervals schemas."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional
import pandas as pd


class AttendanceStatus(str, Enum):
    """Presence-based attendance classification."""

    PRESENT = "Present"
    INSUFFICIENT_PRESENCE = "Insufficient Presence"
    NOT_DETECTED = "Not Detected"
    PENDING_CONFIRMATION = "Pending Confirmation"


@dataclass
class PresenceInterval:
    """A contiguous interval during which a participant was detected."""

    start: float
    end: float
    duration: float

    def to_dict(self) -> Dict[str, Any]:
        """Convert interval to dictionary."""
        return {
            "start": round(self.start, 2),
            "end": round(self.end, 2),
            "duration": round(self.duration, 2),
        }


@dataclass
class ParticipantAttendanceSummary:
    """Evaluated attendance metrics for an individual participant track."""

    track_id: int
    status: str
    first_seen: Optional[float]
    last_seen: Optional[float]
    presence_duration_seconds: float
    presence_percentage: float
    detection_intervals: int
    intervals: List[PresenceInterval] = field(default_factory=list)
    roster_name: Optional[str] = None
    student_id: Optional[str] = None
    notes: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert summary to dictionary representation."""
        return {
            "track_id": self.track_id,
            "roster_name": self.roster_name or "Unassigned",
            "student_id": self.student_id or "",
            "status": self.status,
            "first_seen": round(self.first_seen, 2) if self.first_seen is not None else None,
            "last_seen": round(self.last_seen, 2) if self.last_seen is not None else None,
            "presence_duration_seconds": round(self.presence_duration_seconds, 2),
            "presence_percentage": round(self.presence_percentage, 1),
            "detection_intervals": self.detection_intervals,
            "notes": self.notes or "",
            "intervals": [i.to_dict() for i in self.intervals],
        }


@dataclass
class SessionAttendanceSummary:
    """Aggregated attendance summary for an entire classroom session."""

    session_id: str
    title: str
    session_duration_seconds: float
    total_participants: int
    present_count: int
    insufficient_count: int
    pending_count: int
    attendance_rate: float
    records: List[ParticipantAttendanceSummary] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert session summary to dictionary."""
        return {
            "session_id": self.session_id,
            "title": self.title,
            "session_duration_seconds": round(self.session_duration_seconds, 1),
            "total_participants": self.total_participants,
            "present_count": self.present_count,
            "insufficient_count": self.insufficient_count,
            "pending_count": self.pending_count,
            "attendance_rate": round(self.attendance_rate, 1),
            "records": [r.to_dict() for r in self.records],
        }

    def to_dataframe(self) -> pd.DataFrame:
        """Convert participant records into a tabular pandas DataFrame."""
        if not self.records:
            return pd.DataFrame(
                columns=[
                    "Track ID",
                    "Roster Name",
                    "Student ID",
                    "Status",
                    "First Seen",
                    "Last Seen",
                    "Presence (s)",
                    "Presence %",
                    "Intervals",
                    "Notes",
                ]
            )

        rows = [
            {
                "Track ID": f"#{r.track_id}",
                "Roster Name": r.roster_name or "Unassigned",
                "Student ID": r.student_id or "",
                "Status": r.status,
                "First Seen": f"{r.first_seen:.1f}s" if r.first_seen is not None else "-",
                "Last Seen": f"{r.last_seen:.1f}s" if r.last_seen is not None else "-",
                "Presence (s)": round(r.presence_duration_seconds, 1),
                "Presence %": f"{r.presence_percentage:.1f}%",
                "Intervals": r.detection_intervals,
                "Notes": r.notes or "",
            }
            for r in self.records
        ]
        return pd.DataFrame(rows)


@dataclass
class AttendanceRecord:
    """Database representation of an evaluated attendance record."""

    id: int
    session_id: str
    participant_id: Optional[int]
    track_id: int
    status: str
    first_seen: Optional[float] = None
    last_seen: Optional[float] = None
    presence_duration_seconds: float = 0.0
    presence_percentage: float = 0.0
    detection_intervals: int = 0
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert attendance record to dictionary."""
        return {
            "id": self.id,
            "session_id": self.session_id,
            "participant_id": self.participant_id,
            "track_id": self.track_id,
            "status": self.status,
            "first_seen": self.first_seen,
            "last_seen": self.last_seen,
            "presence_duration_seconds": self.presence_duration_seconds,
            "presence_percentage": self.presence_percentage,
            "detection_intervals": self.detection_intervals,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

