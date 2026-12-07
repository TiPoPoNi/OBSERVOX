"""Centralized Database Management Facade and Repository Exports.

Maintains 100% backward compatibility with all historical test suites, Streamlit components,
and background services while delegating to clean modular repository instances.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from observox.config.logging_config import get_logger
from observox.database.models import init_db
from observox.database.repositories.attendance import AttendanceRepository
from observox.database.repositories.audit import AuditRepository
from observox.database.repositories.base import BaseRepository
from observox.database.repositories.feedback import FeedbackRepository
from observox.database.repositories.model import ModelRepository
from observox.database.repositories.observation import (
    AudioRepository,
    FusionRepository,
    RecommendationRepository,
    TrackingRepository,
)
from observox.database.repositories.session import SessionRepository
from observox.database.repositories.user import UserRepository

logger = get_logger("observox.database.manager")

__all__ = [
    "DatabaseManager",
    "BaseRepository",
    "SessionRepository",
    "AttendanceRepository",
    "TrackingRepository",
    "AudioRepository",
    "FusionRepository",
    "RecommendationRepository",
    "FeedbackRepository",
    "ModelRepository",
    "AuditRepository",
    "UserRepository",
]


class DatabaseManager:
    """Unified Facade managing database lifecycle, schema initialization, and domain repositories."""

    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        # Ensure schema and migrations are up to date
        init_db(self.db_path)

        # Repositories
        self.sessions = SessionRepository(self.db_path)
        self.attendance = AttendanceRepository(self.db_path)
        self.tracking = TrackingRepository(self.db_path)
        self.audio = AudioRepository(self.db_path)
        self.fusion = FusionRepository(self.db_path)
        self.recommendations = RecommendationRepository(self.db_path)
        self.feedback = FeedbackRepository(self.db_path)
        self.models = ModelRepository(self.db_path)
        self.audit = AuditRepository(self.db_path)
        self.users = UserRepository(self.db_path)

    # --- Delegating Methods for Backward Compatibility ---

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
        return self.sessions.create_session(
            session_id,
            title,
            session_type,
            owner_id,
            settings,
            subject=subject,
            is_demo=is_demo,
        )

    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        return self.sessions.get_session(session_id)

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
        return self.sessions.list_sessions(
            limit=limit,
            offset=offset,
            status=status,
            session_type=session_type,
            owner_id=owner_id,
            is_demo=is_demo,
            subject=subject,
        )

    def get_recent_sessions(self, limit: int = 50) -> List[Dict[str, Any]]:
        return self.sessions.get_recent_sessions(limit)

    def update_session_status(
        self,
        session_id: str,
        status: str,
        end_time: Optional[str] = None,
        duration_seconds: Optional[float] = None,
    ) -> bool:
        return self.sessions.update_session_status(session_id, status, end_time, duration_seconds)

    def close_session(
        self,
        session_id: str,
        end_time: Optional[str] = None,
        duration_seconds: Optional[float] = None,
        notes: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        return self.sessions.close_session(session_id, end_time, duration_seconds, notes)

    def delete_session(self, session_id: str) -> bool:
        """Permanently delete a session from database and unlink exported disk artifacts."""
        deleted = self.sessions.delete_session(session_id)
        if deleted:
            try:
                from observox.config.settings import get_config
                cfg = get_config()
                for p in cfg.storage.sessions_dir.glob(f"*{session_id}*"):
                    p.unlink(missing_ok=True)
            except Exception:
                pass
        return deleted

    def purge_expired_sessions(self, retention_days: int = 30) -> int:
        """Purge sessions older than retention_days."""
        return self.sessions.purge_expired_sessions(retention_days)

    def get_unclosed_sessions(self) -> List[Dict[str, Any]]:
        return self.sessions.get_unclosed_sessions()

    def count_overview_stats(self) -> Dict[str, Any]:
        return self.sessions.count_overview_stats()

    def map_roster_participant(
        self,
        session_id: str,
        track_id: int,
        roster_name: str,
        student_id: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> int:
        return self.attendance.map_roster_participant(session_id, track_id, roster_name, student_id, notes)

    def get_participants(self, session_id: str) -> List[Dict[str, Any]]:
        return self.attendance.get_participants(session_id)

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
        self.attendance.record_attendance(
            session_id, track_id, status, first_seen, last_seen,
            presence_duration_seconds, presence_percentage, detection_intervals, participant_id
        )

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
        self.attendance.record_attendance_result(
            session_id=session_id,
            track_id=track_id,
            status=status,
            first_seen=first_seen,
            last_seen=last_seen,
            presence_duration_seconds=presence_duration_seconds,
            presence_percentage=presence_percentage,
            detection_count=detection_count,
            notes=notes,
        )

    def get_attendance_records(self, session_id: str) -> List[Dict[str, Any]]:
        return self.attendance.get_attendance_records(session_id)

    def export_attendance_to_csv(self, session_id: str, output_path: Path | str) -> Path:
        session = self.get_session(session_id) or {"title": "Unknown"}
        return self.attendance.export_attendance_to_csv(session_id, output_path, session.get("title", ""))

    def record_tracking_events_batch(self, events: List[Dict[str, Any]]) -> int:
        return self.tracking.record_tracking_events_batch(events)

    def get_tracking_events(self, session_id: str, track_id: Optional[int] = None) -> List[Dict[str, Any]]:
        return self.tracking.get_tracking_events(session_id, track_id)

    def record_audio_metrics_batch(self, session_id: str, metrics: List[Dict[str, Any]]) -> int:
        return self.audio.record_audio_metrics_batch(session_id, metrics)

    def get_audio_metrics(self, session_id: str) -> List[Dict[str, Any]]:
        return self.audio.get_audio_metrics(session_id)

    def record_fusion_scores_batch(self, session_id: str, scores: List[Dict[str, Any]]) -> int:
        return self.fusion.record_fusion_scores_batch(session_id, scores)

    def get_fusion_scores(self, session_id: str) -> List[Dict[str, Any]]:
        return self.fusion.get_fusion_scores(session_id)

    def record_recommendations_batch(self, session_id: str, recs: List[Dict[str, Any]]) -> int:
        return self.recommendations.record_recommendations_batch(session_id, recs)

    def get_recommendations(self, session_id: str, priority: Optional[str] = None) -> List[Dict[str, Any]]:
        return self.recommendations.get_recommendations(session_id, priority=priority)

    # --- Phase 8 Extended Facade Methods ---

    def record_feedback(
        self,
        session_id: str,
        action: str,
        recommendation_id: Optional[str] = None,
        user_id: Optional[str] = "guest_instructor",
        rating: Optional[int] = None,
        comment: Optional[str] = None,
        rule_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        return self.feedback.record_feedback(
            session_id=session_id,
            action=action,
            recommendation_id=recommendation_id,
            user_id=user_id,
            rating=rating,
            comment=comment,
            rule_name=rule_name,
        )

    def log_audit_event(
        self,
        event_type: str,
        entity_type: str,
        action: str,
        actor_id: str = "system",
        entity_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        ip_address: Optional[str] = None,
        status: str = "success",
    ) -> Dict[str, Any]:
        return self.audit.log_event(
            event_type=event_type,
            entity_type=entity_type,
            action=action,
            actor_id=actor_id,
            entity_id=entity_id,
            details=details,
            ip_address=ip_address,
            status=status,
        )

    # --- Version 2.0 Extensions: Confirmations, Corrections & Persisted Settings ---

    def confirm_or_correct_attendance(
        self,
        session_id: str,
        track_id: int,
        new_status: str,
        reason: str = "Instructor confirmation",
        corrected_by: str = "instructor",
    ) -> Dict[str, Any]:
        corr = self.attendance.confirm_or_correct_attendance(
            session_id=session_id,
            track_id=track_id,
            new_status=new_status,
            reason=reason,
            corrected_by=corrected_by,
        )
        self.log_audit_event(
            event_type="attendance_corrected",
            entity_type="attendance",
            entity_id=session_id,
            actor_id=corrected_by,
            action="confirm_or_correct",
            details={
                "track_id": track_id,
                "previous_status": corr["previous_status"],
                "new_status": new_status,
                "reason": reason,
            },
        )
        return corr

    def get_attendance_corrections(self, session_id: str) -> List[Dict[str, Any]]:
        return self.attendance.get_attendance_corrections(session_id)

    def import_roster_csv(self, session_id: str, csv_content: str) -> int:
        count = self.attendance.import_roster_csv(session_id, csv_content)
        if count > 0:
            self.log_audit_event(
                event_type="roster_imported",
                entity_type="attendance",
                entity_id=session_id,
                action="import_csv",
                details={"mapped_count": count},
            )
        return count

    def save_setting(self, key: str, value: Any) -> None:
        import json
        from observox.database.connection import get_connection, get_current_iso_timestamp

        now = get_current_iso_timestamp()
        val_json = json.dumps(value)
        with get_connection(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO app_settings (key, value_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value_json = excluded.value_json,
                    updated_at = excluded.updated_at;
                """,
                (key, val_json, now),
            )

    def load_settings(self) -> Dict[str, Any]:
        import json
        from observox.database.connection import get_connection

        results: Dict[str, Any] = {}
        with get_connection(self.db_path) as conn:
            rows = conn.execute("SELECT key, value_json FROM app_settings;").fetchall()
            for r in rows:
                try:
                    results[r["key"]] = json.loads(r["value_json"])
                except Exception:
                    continue
        return results

    def reset_settings(self) -> None:
        from observox.database.connection import get_connection

        with get_connection(self.db_path) as conn:
            conn.execute("DELETE FROM app_settings;")

    def ping(self) -> float:
        """Check SQLite database connectivity and return query latency in milliseconds."""
        from observox.database.connection import SQLiteEngine

        return SQLiteEngine(self.db_path).ping()
