"""Attendance Repository handling participant rosters, presence records, and CSV exports."""

from __future__ import annotations

import csv
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from observox.config.logging_config import get_logger
from observox.database.connection import get_connection, get_current_iso_timestamp
from observox.database.repositories.base import BaseRepository

logger = get_logger("observox.database.repositories.attendance")


class AttendanceRepository(BaseRepository):
    """Repository handling participant mappings and attendance records."""

    def map_roster_participant(
        self,
        session_id: str,
        track_id: int,
        roster_name: str,
        student_id: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> int:
        """Manually map an anonymous track ID to a student roster entry."""
        now = get_current_iso_timestamp()
        query = """
            INSERT INTO participants (session_id, track_id, roster_name, student_id, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(session_id, track_id) DO UPDATE SET
                roster_name = excluded.roster_name,
                student_id = excluded.student_id,
                notes = excluded.notes;
        """
        params = (session_id, track_id, roster_name, student_id, notes, now)

        with get_connection(self.db_path) as conn:
            cursor = conn.execute(query, params)
            participant_id = cursor.lastrowid

            # Associate with existing attendance record if present
            conn.execute(
                """
                UPDATE attendance_records
                SET participant_id = ?, updated_at = ?
                WHERE session_id = ? AND track_id = ?;
                """,
                (participant_id, now, session_id, track_id),
            )

        logger.info("Mapped track %d in session %s to '%s'", track_id, session_id, roster_name)
        return participant_id or 0

    def get_participants(self, session_id: str) -> List[Dict[str, Any]]:
        """Get all participant mappings for a session."""
        query = "SELECT * FROM participants WHERE session_id = ? ORDER BY track_id ASC;"
        return self.fetch_all(query, (session_id,))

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
        """Insert or update an attendance record for a participant track."""
        now = get_current_iso_timestamp()
        query = """
            INSERT INTO attendance_records (
                session_id, participant_id, track_id, status, first_seen,
                last_seen, presence_duration_seconds, presence_percentage,
                detection_intervals, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(session_id, track_id) DO UPDATE SET
                participant_id = COALESCE(excluded.participant_id, attendance_records.participant_id),
                status = excluded.status,
                first_seen = excluded.first_seen,
                last_seen = excluded.last_seen,
                presence_duration_seconds = excluded.presence_duration_seconds,
                presence_percentage = excluded.presence_percentage,
                detection_intervals = excluded.detection_intervals,
                updated_at = excluded.updated_at;
        """
        params = (
            session_id,
            participant_id,
            track_id,
            status,
            first_seen,
            last_seen,
            presence_duration_seconds,
            presence_percentage,
            detection_intervals,
            now,
            now,
        )

        with get_connection(self.db_path) as conn:
            conn.execute(query, params)

    def record_attendance_result(
        self,
        session_id: str,
        track_id: int,
        status: str,
        presence_duration_seconds: float = 0.0,
        presence_percentage: float = 0.0,
        detection_count: int = 0,
        notes: Optional[str] = None,
        first_seen: Optional[float] = None,
        last_seen: Optional[float] = None,
    ) -> None:
        """Alias for record_attendance for backward compatibility."""
        self.record_attendance(
            session_id=session_id,
            track_id=track_id,
            status=status,
            first_seen=first_seen,
            last_seen=last_seen or presence_duration_seconds,
            presence_duration_seconds=presence_duration_seconds,
            presence_percentage=presence_percentage,
            detection_intervals=detection_count,
        )

    def get_attendance_records(
        self,
        session_id: str,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """Retrieve attendance records joined with participant roster info."""
        query = """
            SELECT 
                a.id,
                a.session_id,
                a.track_id,
                a.status,
                a.first_seen,
                a.last_seen,
                a.presence_duration_seconds,
                a.presence_percentage,
                a.detection_intervals,
                a.created_at,
                a.updated_at,
                p.roster_name,
                p.student_id,
                p.notes
            FROM attendance_records a
            LEFT JOIN participants p ON a.session_id = p.session_id AND a.track_id = p.track_id
            WHERE a.session_id = ?
            ORDER BY a.track_id ASC
        """
        params: List[Any] = [session_id]
        if limit is not None:
            query += " LIMIT ?"
            params.append(limit)
            if offset is not None:
                query += " OFFSET ?"
                params.append(offset)

        return self.fetch_all(query, tuple(params))

    def count_attendance_records(self, session_id: str) -> int:
        """Count total attendance records for a session."""
        row = self.fetch_one("SELECT COUNT(*) as count FROM attendance_records WHERE session_id = ?;", (session_id,))
        return int(row["count"]) if row else 0

    def get_attendance_summary(self, session_id: str) -> Dict[str, Any]:
        """Compute aggregated attendance metrics for a session."""
        records = self.get_attendance_records(session_id)
        total = len(records)
        present = sum(1 for r in records if r["status"] == "present")
        insufficient = sum(1 for r in records if r["status"] == "insufficient_presence")
        pending = sum(1 for r in records if r["status"] == "pending_confirmation")
        avg_presence = round(sum(r["presence_percentage"] for r in records) / total, 1) if total > 0 else 0.0

        return {
            "session_id": session_id,
            "total_participants": total,
            "present_count": present,
            "insufficient_count": insufficient,
            "pending_count": pending,
            "average_presence_percentage": avg_presence,
            "records": records,
        }

    def export_attendance_to_csv(self, session_id: str, output_path: Path | str, session_title: str = "") -> Path:
        """Export attendance records to a standardized CSV format."""
        out_path = Path(output_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        records = self.get_attendance_records(session_id)

        with open(out_path, mode="w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["OBSERVOX ATTENDANCE EXPORT"])
            writer.writerow(["Session ID", session_id])
            writer.writerow(["Session Title", session_title])
            writer.writerow(["Generated At", get_current_iso_timestamp()])
            writer.writerow([])
            writer.writerow([
                "Track ID",
                "Roster Name",
                "Student ID",
                "Status",
                "First Seen (s)",
                "Last Seen (s)",
                "Presence Duration (s)",
                "Presence (%)",
                "Detection Intervals",
                "Notes",
            ])
            for r in records:
                writer.writerow([
                    r["track_id"],
                    r.get("roster_name") or f"Anonymous Track #{r['track_id']}",
                    r.get("student_id") or "N/A",
                    r["status"],
                    f"{r.get('first_seen', 0.0):.1f}" if r.get("first_seen") is not None else "0.0",
                    f"{r.get('last_seen', 0.0):.1f}" if r.get("last_seen") is not None else "0.0",
                    f"{r.get('presence_duration_seconds', 0.0):.1f}",
                    f"{r.get('presence_percentage', 0.0):.1f}%",
                    r.get("detection_intervals", 0),
                    r.get("notes") or "",
                ])

        logger.info("Exported %d attendance records to %s", len(records), out_path)
        return out_path

