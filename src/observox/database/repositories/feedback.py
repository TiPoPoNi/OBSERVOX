"""Feedback Repository managing instructor actions on recommendations."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional
import uuid

from observox.config.logging_config import get_logger
from observox.database.connection import get_current_iso_timestamp
from observox.database.repositories.base import BaseRepository

logger = get_logger("observox.database.repositories.feedback")


class FeedbackRepository(BaseRepository):
    """Repository managing instructor feedback on pedagogical recommendations."""

    def record_feedback(
        self,
        session_id: str,
        action: str,
        recommendation_id: Optional[str] = None,
        user_id: Optional[str] = "guest_instructor",
        rating: Optional[int] = None,
        comment: Optional[str] = None,
        rule_name: Optional[str] = None,
        feedback_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Record instructor response (accept, dismiss, mark_useful, mark_irrelevant)."""
        fb_id = feedback_id or f"fb-{uuid.uuid4().hex[:12]}"
        now = get_current_iso_timestamp()

        query = """
            INSERT INTO instructor_feedback (
                id, recommendation_id, session_id, user_id, action, rating, comment, rule_name, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
        """
        params = (fb_id, recommendation_id, session_id, user_id, action, rating, comment, rule_name, now)
        self.execute(query, params)

        logger.info("Recorded feedback %s on rec '%s' (action='%s')", fb_id, recommendation_id, action)
        return {
            "id": fb_id,
            "recommendation_id": recommendation_id,
            "session_id": session_id,
            "user_id": user_id,
            "action": action,
            "rating": rating,
            "comment": comment,
            "rule_name": rule_name,
            "created_at": now,
        }

    def get_feedback_by_session(self, session_id: str) -> List[Dict[str, Any]]:
        """Retrieve all feedback logged for a given session."""
        query = "SELECT * FROM instructor_feedback WHERE session_id = ? ORDER BY created_at ASC;"
        return self.fetch_all(query, (session_id,))

    def get_feedback_by_recommendation(self, recommendation_id: str) -> List[Dict[str, Any]]:
        """Retrieve feedback entries for a specific recommendation ID."""
        query = "SELECT * FROM instructor_feedback WHERE recommendation_id = ? ORDER BY created_at ASC;"
        return self.fetch_all(query, (recommendation_id,))

    def get_feedback_stats(self) -> Dict[str, Any]:
        """Compute aggregated feedback metrics across all recorded sessions."""
        query = """
            SELECT 
                COUNT(*) as total_feedback,
                SUM(CASE WHEN action = 'accept' THEN 1 ELSE 0 END) as accepted,
                SUM(CASE WHEN action = 'dismiss' THEN 1 ELSE 0 END) as dismissed,
                SUM(CASE WHEN action = 'mark_useful' THEN 1 ELSE 0 END) as useful,
                SUM(CASE WHEN action = 'mark_irrelevant' THEN 1 ELSE 0 END) as irrelevant,
                AVG(rating) as avg_rating
            FROM instructor_feedback;
        """
        row = self.fetch_one(query) or {}
        total = int(row.get("total_feedback") or 0)
        accepted = int(row.get("accepted") or 0)
        dismissed = int(row.get("dismissed") or 0)

        acceptance_rate = round((accepted / total) * 100.0, 1) if total > 0 else 0.0
        dismissal_rate = round((dismissed / total) * 100.0, 1) if total > 0 else 0.0

        return {
            "total_feedback_events": total,
            "accepted_count": accepted,
            "dismissed_count": dismissed,
            "useful_count": int(row.get("useful") or 0),
            "irrelevant_count": int(row.get("irrelevant") or 0),
            "acceptance_rate": acceptance_rate,
            "dismissal_rate": dismissal_rate,
            "average_rating": round(float(row.get("avg_rating") or 0.0), 2) if row.get("avg_rating") else None,
        }

