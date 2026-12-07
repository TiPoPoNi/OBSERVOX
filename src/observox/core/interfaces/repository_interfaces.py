"""Repository protocols for persistence abstraction."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Protocol, runtime_checkable


@runtime_checkable
class ISessionRepository(Protocol):
    """Protocol for observation session CRUD operations."""

    def create_session(self, session_id: str, title: str) -> Dict[str, Any]:
        """Create a new session record."""
        ...

    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve session by ID."""
        ...

    def list_sessions(self, limit: int = 50) -> List[Dict[str, Any]]:
        """List recent sessions."""
        ...

    def update_session_status(
        self,
        session_id: str,
        status: str,
        end_time: Optional[str] = None,
        duration_seconds: Optional[float] = None,
    ) -> bool:
        """Update session lifecycle status."""
        ...


@runtime_checkable
class IAttendanceRepository(Protocol):
    """Protocol for attendance records and roster mappings."""

    def record_attendance(
        self,
        session_id: str,
        track_id: int,
        status: str,
        first_seen: Optional[float] = None,
        last_seen: Optional[float] = None,
        presence_duration_seconds: float = 0.0,
        presence_percentage: float = 0.0,
        detection_intervals: int = 0,
        participant_id: Optional[int] = None,
    ) -> None:
        """Upsert an attendance record."""
        ...

    def get_attendance_records(self, session_id: str) -> List[Dict[str, Any]]:
        """Fetch attendance records for a session."""
        ...

    def map_roster_participant(
        self,
        session_id: str,
        track_id: int,
        roster_name: str,
        student_id: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> int:
        """Map an anonymous track ID to a student roster entry."""
        ...

    def get_participants(self, session_id: str) -> List[Dict[str, Any]]:
        """Get all participant mappings for a session."""
        ...

