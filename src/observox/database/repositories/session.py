"""Session Repository managing session lifecycle, ownership, pagination, and crash recovery."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from typing import Any, Dict, List, Optional

from observox.config.logging_config import get_logger
from observox.core.schemas.session import SessionStatus
from observox.database.connection import get_connection, get_current_iso_timestamp
from observox.database.repositories.base import BaseRepository

logger = get_logger("observox.database.repositories.session")


class SessionRepository(BaseRepository):
    """Repository handling session lifecycle, ownership, and persistence."""

    def create_session(
        self,
        session_id: str,
        title: str,
        session_type: str = "lecture",
        owner_id: str = "guest_instructor",
        settings: Optional[Dict[str, Any]] = None,
        subject: str = "General",
        is_demo: bool = False,
    ) -> Dict[str, Any]:
        """Create a new session record with ownership, subject, and synthetic-demo isolation flag."""
        now = get_current_iso_timestamp()
        settings_str = json.dumps(settings or {})
        demo_int = 1 if is_demo else 0

        query = """
            INSERT INTO sessions (
                id, title, start_time, duration_seconds, status,
                created_at, updated_at, session_type, owner_id, settings_json, subject, is_demo
            )
            VALUES (?, ?, ?, 0.0, ?, ?, ?, ?, ?, ?, ?, ?);
        """
        params = (
            session_id,
            title,
            now,
            SessionStatus.ACTIVE.value,
            now,
            now,
            session_type,
            owner_id,
            settings_str,
            subject,
            demo_int,
        )

        with get_connection(self.db_path) as conn:
            conn.execute(query, params)

        logger.info(
            "Created session %s ('%s', subject='%s', type='%s', is_demo=%s)",
            session_id,
            title,
            subject,
            session_type,
            is_demo,
        )
        return {
            "id": session_id,
            "session_id": session_id,
            "title": title,
            "subject": subject,
            "is_demo": bool(demo_int),
            "session_type": session_type,
            "owner_id": owner_id,
            "settings": settings or {},
            "start_time": now,
            "duration_seconds": 0.0,
            "status": SessionStatus.ACTIVE.value,
            "created_at": now,
            "updated_at": now,
        }

    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve a session by ID with compatibility aliases."""
        query = "SELECT * FROM sessions WHERE id = ?;"
        row = self.fetch_one(query, (session_id,))
        if row:
            row["session_id"] = row.get("id")
            row["is_demo"] = bool(row.get("is_demo", 0))
            row["subject"] = row.get("subject") or "General"
            if "settings_json" in row and isinstance(row["settings_json"], str):
                try:
                    row["settings"] = json.loads(row["settings_json"])
                except Exception:
                    row["settings"] = {}
        return row

    def list_sessions(
        self,
        limit: int = 50,
        offset: int = 0,
        status: Optional[str] = None,
        session_type: Optional[str] = None,
        owner_id: Optional[str] = None,
        is_demo: Optional[bool] = None,
        subject: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """List sessions sorted by creation time descending with pagination and filters."""
        conditions = []
        params: List[Any] = []

        if status:
            conditions.append("status = ?")
            params.append(status)
        if session_type:
            conditions.append("session_type = ?")
            params.append(session_type)
        if owner_id:
            conditions.append("owner_id = ?")
            params.append(owner_id)
        if is_demo is not None:
            conditions.append("is_demo = ?")
            params.append(1 if is_demo else 0)
        if subject:
            conditions.append("subject = ?")
            params.append(subject)

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        query = f"SELECT * FROM sessions {where_clause} ORDER BY created_at DESC LIMIT ? OFFSET ?;"
        params.extend([limit, offset])

        rows = self.fetch_all(query, tuple(params))
        for row in rows:
            row["session_id"] = row.get("id")
            row["is_demo"] = bool(row.get("is_demo", 0))
            row["subject"] = row.get("subject") or "General"
            if "settings_json" in row and isinstance(row["settings_json"], str):
                try:
                    row["settings"] = json.loads(row["settings_json"])
                except Exception:
                    row["settings"] = {}
        return rows

    def count_sessions(
        self,
        status: Optional[str] = None,
        session_type: Optional[str] = None,
        owner_id: Optional[str] = None,
        is_demo: Optional[bool] = None,
    ) -> int:
        """Count total sessions matching filter criteria."""
        conditions = []
        params: List[Any] = []

        if status:
            conditions.append("status = ?")
            params.append(status)
        if session_type:
            conditions.append("session_type = ?")
            params.append(session_type)
        if owner_id:
            conditions.append("owner_id = ?")
            params.append(owner_id)
        if is_demo is not None:
            conditions.append("is_demo = ?")
            params.append(1 if is_demo else 0)

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        query = f"SELECT COUNT(*) as count FROM sessions {where_clause};"
        row = self.fetch_one(query, tuple(params))
        return int(row["count"]) if row else 0

    def get_recent_sessions(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Alias for list_sessions for backward compatibility."""
        return self.list_sessions(limit=limit, offset=0)

    def update_session_status(
        self,
        session_id: str,
        status: str,
        end_time: Optional[str] = None,
        duration_seconds: Optional[float] = None,
    ) -> bool:
        """Update session status and completion metrics."""
        now = get_current_iso_timestamp()
        fields = ["status = ?", "updated_at = ?"]
        params: List[Any] = [status, now]

        if end_time is not None:
            fields.append("end_time = ?")
            params.append(end_time)

        if duration_seconds is not None:
            fields.append("duration_seconds = ?")
            params.append(duration_seconds)

        params.append(session_id)
        query = f"UPDATE sessions SET {', '.join(fields)} WHERE id = ?;"

        with get_connection(self.db_path) as conn:
            cursor = conn.execute(query, tuple(params))
            return cursor.rowcount > 0

    def close_session(
        self,
        session_id: str,
        end_time: Optional[str] = None,
        duration_seconds: Optional[float] = None,
        notes: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Safely close an active session, preventing redundant closures."""
        session = self.get_session(session_id)
        if not session:
            return None

        if session.get("status") == SessionStatus.COMPLETED.value:
            logger.info("Session %s is already completed.", session_id)
            return session

        end_ts = end_time or get_current_iso_timestamp()
        dur = duration_seconds
        if dur is None:
            try:
                start_dt = datetime.fromisoformat(session["start_time"].replace("Z", "+00:00"))
                end_dt = datetime.fromisoformat(end_ts.replace("Z", "+00:00"))
                dur = max(0.0, (end_dt - start_dt).total_seconds())
            except Exception:
                dur = float(session.get("duration_seconds") or 0.0)

        self.update_session_status(
            session_id=session_id,
            status=SessionStatus.COMPLETED.value,
            end_time=end_ts,
            duration_seconds=dur,
        )
        return self.get_session(session_id)

    def get_unclosed_sessions(self) -> List[Dict[str, Any]]:
        """Retrieve active or paused sessions eligible for crash recovery."""
        query = """
            SELECT * FROM sessions
            WHERE status IN ('active', 'paused')
            ORDER BY created_at DESC;
        """
        rows = self.fetch_all(query)
        for r in rows:
            r["session_id"] = r.get("id")
        return rows

    def delete_session(self, session_id: str) -> bool:
        """Permanently delete a session and all its cascading records from the database."""
        with get_connection(self.db_path) as conn:
            cursor = conn.execute("DELETE FROM sessions WHERE id = ?;", (session_id,))
            deleted = cursor.rowcount > 0

        if deleted:
            logger.info("Permanently deleted session %s and all associated records.", session_id)
        return deleted

    def purge_expired_sessions(self, retention_days: int) -> int:
        """Purge sessions older than retention_days according to data retention policy."""
        if retention_days <= 0:
            return 0
        cutoff = datetime.now(timezone.utc) - timedelta(days=retention_days)
        cutoff_iso = cutoff.isoformat()

        with get_connection(self.db_path) as conn:
            cursor = conn.execute("DELETE FROM sessions WHERE created_at < ?;", (cutoff_iso,))
            purged = cursor.rowcount

        if purged > 0:
            logger.info("Purged %d expired sessions older than %d days (cutoff: %s).", purged, retention_days, cutoff_iso)
        return purged

    def count_overview_stats(self) -> Dict[str, Any]:
        """Compute aggregated statistics for system dashboard overview."""
        with get_connection(self.db_path) as conn:
            total_sessions = conn.execute("SELECT COUNT(*) FROM sessions;").fetchone()[0]
            demo_sessions = conn.execute("SELECT COUNT(*) FROM sessions WHERE is_demo = 1;").fetchone()[0]
            total_records = conn.execute("SELECT COUNT(*) FROM attendance_records;").fetchone()[0]
            confirmed_records = conn.execute(
                "SELECT COUNT(*) FROM attendance_records WHERE is_confirmed = 1 OR LOWER(status) LIKE 'confirmed%';"
            ).fetchone()[0]
            avg_presence_row = conn.execute(
                "SELECT AVG(presence_percentage) FROM attendance_records WHERE LOWER(status) LIKE '%present%';"
            ).fetchone()
            avg_presence = (
                avg_presence_row[0]
                if avg_presence_row and avg_presence_row[0] is not None
                else 0.0
            )

        return {
            "total_sessions": total_sessions,
            "demo_sessions": demo_sessions,
            "private_sessions": max(0, total_sessions - demo_sessions),
            "total_attendance_records": total_records,
            "confirmed_attendance_records": confirmed_records,
            "avg_presence_percentage": round(float(avg_presence), 1),
        }
