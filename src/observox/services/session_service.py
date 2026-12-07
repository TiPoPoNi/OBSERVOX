"""Session orchestration service."""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from observox.config.logging_config import get_logger
from observox.core.schemas.attendance import SessionAttendanceSummary
from observox.core.schemas.session import SessionStatus
from observox.database.repository import DatabaseManager
from observox.vision.presence import PresenceAttendanceEngine

logger = get_logger("observox.services.session")


class SessionService:
    """Business service orchestrating session lifecycles, roster mappings, and recovery."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def start_session(
        self,
        title: str,
        subject: str = "General",
        session_type: str = "lecture",
        is_demo: bool = False,
    ) -> str:
        """Create and start a new observation session.

        Args:
            title: Human-readable session title.
            subject: Course or subject label.
            session_type: Pedagogical mode ('lecture', 'interactive_seminar', etc.).
            is_demo: True if this is a sandboxed synthetic demonstration session.

        Returns:
            str: Generated unique session identifier.
        """
        session_id = f"sess-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S-%f')[:19]}"
        self.db.create_session(
            session_id,
            title,
            session_type=session_type,
            subject=subject,
            is_demo=is_demo,
        )
        logger.info("Session '%s' (subject='%s', is_demo=%s) started with ID: %s", title, subject, is_demo, session_id)
        return session_id

    def finalize_session(
        self,
        session_id: str,
        title: str,
        elapsed_seconds: float,
        track_events: Dict[int, List[float]],
        attendance_engine: Optional[PresenceAttendanceEngine] = None,
    ) -> SessionAttendanceSummary:
        """Finalize an active session and evaluate presence attendance.

        Args:
            session_id: Session identifier.
            title: Session title.
            elapsed_seconds: Total duration in seconds.
            track_events: Mapping from track ID to list of detection timestamps.
            attendance_engine: Optional PresenceAttendanceEngine instance.

        Returns:
            SessionAttendanceSummary: Evaluated attendance summary.
        """
        engine = attendance_engine or PresenceAttendanceEngine()

        summary = engine.evaluate_session(
            session_id=session_id,
            title=title,
            session_duration_seconds=elapsed_seconds,
            track_events=track_events,
            is_in_progress=False,
        )

        for r in summary.records:
            self.db.record_attendance(
                session_id=session_id,
                track_id=r.track_id,
                status=r.status,
                first_seen=r.first_seen,
                last_seen=r.last_seen,
                presence_duration_seconds=r.presence_duration_seconds,
                presence_percentage=r.presence_percentage,
                detection_intervals=r.detection_intervals,
            )

        self.db.update_session_status(
            session_id=session_id,
            status=SessionStatus.COMPLETED.value,
            end_time=datetime.now(timezone.utc).isoformat(),
            duration_seconds=elapsed_seconds,
        )

        logger.info("Session %s finalized. Duration: %.1fs, Attendees: %d", session_id, elapsed_seconds, len(summary.records))
        return summary

    def map_roster_participant(
        self,
        session_id: str,
        track_id: int,
        roster_name: str,
        student_id: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> int:
        """Map an anonymous track ID to a named student roster entry."""
        return self.db.map_roster_participant(
            session_id=session_id,
            track_id=track_id,
            roster_name=roster_name,
            student_id=student_id,
            notes=notes,
        )

    def list_sessions(self, limit: int = 50) -> List[Dict[str, Any]]:
        """List recent observation sessions."""
        return self.db.list_sessions(limit=limit)

    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve session record by identifier."""
        return self.db.get_session(session_id)

