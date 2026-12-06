"""Presence-based attendance evaluation engine.

Converts raw face detection and tracking events into sustained presence metrics
and attendance classifications without external cloud services or biometric databases.
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from observox.config.logging_config import get_logger
from observox.core.schemas.attendance import (
    AttendanceStatus,
    ParticipantAttendanceSummary,
    PresenceInterval,
    SessionAttendanceSummary,
)
from observox.database.repository import DatabaseManager

logger = get_logger("observox.vision.presence")


class PresenceAttendanceEngine:
    """Evaluates presence durations and calculates classroom attendance records."""

    def __init__(
        self,
        min_presence_percentage: float = 75.0,
        min_presence_duration_seconds: float = 300.0,
        max_disappearance_seconds: float = 30.0,
        min_detection_quantum_seconds: float = 1.0,
        borderline_tolerance_percentage: float = 10.0,
    ) -> None:
        """Initialize the presence attendance evaluation engine.

        Args:
            min_presence_percentage: Required presence percentage to mark 'Present'.
            min_presence_duration_seconds: Cumulative presence in seconds required.
            max_disappearance_seconds: Maximum tolerated disappearance before splitting intervals.
            min_detection_quantum_seconds: Minimum duration credited to an isolated single detection.
            borderline_tolerance_percentage: Tolerance below min_presence_percentage classified as 'Pending Confirmation'.
        """
        self.min_presence_percentage = min_presence_percentage
        self.min_presence_duration_seconds = min_presence_duration_seconds
        self.max_disappearance_seconds = max_disappearance_seconds
        self.min_detection_quantum_seconds = min_detection_quantum_seconds
        self.borderline_tolerance_percentage = borderline_tolerance_percentage

    def calculate_presence_intervals(
        self,
        timestamps: List[float],
    ) -> Tuple[List[PresenceInterval], float]:
        """Group detection timestamps into contiguous presence intervals.

        Handles intermittent detections, brief head-turns, and long departures.

        Args:
            timestamps: Raw sequence of detection timestamps.

        Returns:
            Tuple[List[PresenceInterval], float]: (intervals_list, total_duration_seconds)
        """
        valid_ts = sorted([t for t in timestamps if t is not None and t >= 0.0])
        if not valid_ts:
            return [], 0.0

        intervals: List[PresenceInterval] = []
        cur_start = valid_ts[0]
        cur_end = valid_ts[0]

        for ts in valid_ts[1:]:
            gap = ts - cur_end
            if gap <= self.max_disappearance_seconds:
                cur_end = ts
            else:
                interval_dur = max(self.min_detection_quantum_seconds, cur_end - cur_start)
                intervals.append(
                    PresenceInterval(
                        start=cur_start,
                        end=cur_end,
                        duration=interval_dur,
                    )
                )
                cur_start = ts
                cur_end = ts

        final_dur = max(self.min_detection_quantum_seconds, cur_end - cur_start)
        intervals.append(
            PresenceInterval(
                start=cur_start,
                end=cur_end,
                duration=final_dur,
            )
        )

        total_duration = sum(i.duration for i in intervals)
        return intervals, total_duration

    def classify_status(
        self,
        presence_duration_seconds: float,
        presence_percentage: float,
        is_in_progress: bool = False,
    ) -> str:
        """Classify presence into an AttendanceStatus enum value.

        Args:
            presence_duration_seconds: Cumulative presence in seconds.
            presence_percentage: Presence percentage over session duration.
            is_in_progress: Whether the session is currently active.

        Returns:
            str: Attendance status string.
        """
        if presence_duration_seconds <= 0.0:
            return AttendanceStatus.NOT_DETECTED.value

        meets_pct = presence_percentage >= self.min_presence_percentage
        meets_dur = presence_duration_seconds >= self.min_presence_duration_seconds

        if meets_pct and meets_dur:
            return AttendanceStatus.PRESENT.value

        borderline_pct = max(0.0, self.min_presence_percentage - self.borderline_tolerance_percentage)
        is_borderline = presence_percentage >= borderline_pct

        if is_in_progress or is_borderline:
            return AttendanceStatus.PENDING_CONFIRMATION.value

        return AttendanceStatus.INSUFFICIENT_PRESENCE.value

    def evaluate_track(
        self,
        track_id: int,
        timestamps: List[float],
        session_duration_seconds: float,
        roster_name: Optional[str] = None,
        student_id: Optional[str] = None,
        notes: Optional[str] = None,
        is_in_progress: bool = False,
    ) -> ParticipantAttendanceSummary:
        """Evaluate attendance for a single participant track.

        Args:
            track_id: Track identifier.
            timestamps: List of detection timestamps.
            session_duration_seconds: Total duration of the session in seconds.
            roster_name: Optional teacher-assigned roster name.
            student_id: Optional student identification number.
            notes: Optional instructor notes.
            is_in_progress: Whether the session is currently underway.

        Returns:
            ParticipantAttendanceSummary: Detailed attendance evaluation.
        """
        intervals, presence_duration = self.calculate_presence_intervals(timestamps)

        first_seen = timestamps[0] if timestamps else None
        last_seen = timestamps[-1] if timestamps else None

        if session_duration_seconds > 0.0:
            presence_pct = min(100.0, (presence_duration / session_duration_seconds) * 100.0)
        else:
            presence_pct = 100.0 if presence_duration > 0 else 0.0

        status = self.classify_status(
            presence_duration_seconds=presence_duration,
            presence_percentage=presence_pct,
            is_in_progress=is_in_progress,
        )

        return ParticipantAttendanceSummary(
            track_id=track_id,
            status=status,
            first_seen=first_seen,
            last_seen=last_seen,
            presence_duration_seconds=presence_duration,
            presence_percentage=presence_pct,
            detection_intervals=len(intervals),
            intervals=intervals,
            roster_name=roster_name,
            student_id=student_id,
            notes=notes,
        )

    def evaluate_session(
        self,
        session_id: str,
        title: str,
        session_duration_seconds: float,
        track_events: Dict[int, List[float]],
        roster_mappings: Optional[Dict[int, Dict[str, str]]] = None,
        is_in_progress: bool = False,
    ) -> SessionAttendanceSummary:
        """Evaluate attendance across all participants in a session.

        Args:
            session_id: Session identifier.
            title: Human-readable session title.
            session_duration_seconds: Total session duration.
            track_events: Mapping from track_id to sequence of timestamps.
            roster_mappings: Optional instructor mappings: track_id -> {roster_name, student_id, notes}.
            is_in_progress: Flag indicating whether session is still active.

        Returns:
            SessionAttendanceSummary: Aggregated session attendance report.
        """
        mappings = roster_mappings or {}
        records: List[ParticipantAttendanceSummary] = []

        for track_id, ts_list in track_events.items():
            m = mappings.get(track_id, {})
            record = self.evaluate_track(
                track_id=track_id,
                timestamps=ts_list,
                session_duration_seconds=session_duration_seconds,
                roster_name=m.get("roster_name"),
                student_id=m.get("student_id"),
                notes=m.get("notes"),
                is_in_progress=is_in_progress,
            )
            records.append(record)

        records.sort(key=lambda r: r.track_id)

        present_count = sum(1 for r in records if r.status == AttendanceStatus.PRESENT.value)
        insufficient_count = sum(1 for r in records if r.status == AttendanceStatus.INSUFFICIENT_PRESENCE.value)
        pending_count = sum(1 for r in records if r.status == AttendanceStatus.PENDING_CONFIRMATION.value)

        total = len(records)
        rate = (present_count / total * 100.0) if total > 0 else 0.0

        return SessionAttendanceSummary(
            session_id=session_id,
            title=title,
            session_duration_seconds=session_duration_seconds,
            total_participants=total,
            present_count=present_count,
            insufficient_count=insufficient_count,
            pending_count=pending_count,
            attendance_rate=rate,
            records=records,
        )

    def recover_session(
        self,
        db: DatabaseManager,
        session_id: str,
    ) -> Optional[SessionAttendanceSummary]:
        """Reconstruct attendance records from persisted tracking events after interruption.

        Args:
            db: Initialized DatabaseManager.
            session_id: Identifier of the interrupted session.

        Returns:
            Optional[SessionAttendanceSummary]: Reconstructed attendance state, or None if session missing.
        """
        session_data = db.get_session(session_id)
        if not session_data:
            logger.warning("Cannot recover session %s: not found in database.", session_id)
            return None

        events = db.get_tracking_events(session_id)
        logger.info("Recovering session %s with %d stored tracking events.", session_id, len(events))

        track_events: Dict[int, List[float]] = {}
        for ev in events:
            tid = ev["track_id"]
            ts = ev["timestamp"]
            track_events.setdefault(tid, []).append(ts)

        participants = db.get_participants(session_id)
        roster_mappings: Dict[int, Dict[str, str]] = {}
        for p in participants:
            roster_mappings[p["track_id"]] = {
                "roster_name": p.get("roster_name") or "",
                "student_id": p.get("student_id") or "",
                "notes": p.get("notes") or "",
            }

        duration = session_data.get("duration_seconds") or 0.0
        if duration <= 0.0 and events:
            duration = max(ev["timestamp"] for ev in events) - min(ev["timestamp"] for ev in events)

        summary = self.evaluate_session(
            session_id=session_id,
            title=session_data.get("title", "Recovered Session"),
            session_duration_seconds=max(1.0, duration),
            track_events=track_events,
            roster_mappings=roster_mappings,
            is_in_progress=False,
        )

        for r in summary.records:
            db.record_attendance(
                session_id=session_id,
                track_id=r.track_id,
                status=r.status,
                first_seen=r.first_seen,
                last_seen=r.last_seen,
                presence_duration_seconds=r.presence_duration_seconds,
                presence_percentage=r.presence_percentage,
                detection_intervals=r.detection_intervals,
            )

        logger.info("Successfully recovered and updated attendance for session %s.", session_id)
        return summary

    def export_summary_to_csv(
        self,
        summary: SessionAttendanceSummary,
        output_path: Path | str,
    ) -> Path:
        """Export session attendance summary to CSV file."""
        out_path = Path(output_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)

        fieldnames = [
            "session_id",
            "session_title",
            "session_duration_seconds",
            "track_id",
            "roster_name",
            "student_id",
            "status",
            "first_seen_seconds",
            "last_seen_seconds",
            "presence_duration_seconds",
            "presence_percentage",
            "detection_intervals",
            "notes",
        ]

        with open(out_path, mode="w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for r in summary.records:
                writer.writerow(
                    {
                        "session_id": summary.session_id,
                        "session_title": summary.title,
                        "session_duration_seconds": round(summary.session_duration_seconds, 1),
                        "track_id": r.track_id,
                        "roster_name": r.roster_name or "Unassigned",
                        "student_id": r.student_id or "",
                        "status": r.status,
                        "first_seen_seconds": round(r.first_seen, 2) if r.first_seen is not None else "",
                        "last_seen_seconds": round(r.last_seen, 2) if r.last_seen is not None else "",
                        "presence_duration_seconds": round(r.presence_duration_seconds, 2),
                        "presence_percentage": round(r.presence_percentage, 1),
                        "detection_intervals": r.detection_intervals,
                        "notes": r.notes or "",
                    }
                )

        logger.info("Exported session summary CSV to %s", out_path)
        return out_path

