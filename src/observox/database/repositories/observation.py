"""Observation Repositories for visual tracking, audio features, fusion timeline, and recommendations."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from observox.config.logging_config import get_logger
from observox.database.connection import get_connection
from observox.database.repositories.base import BaseRepository

logger = get_logger("observox.database.repositories.observation")


class TrackingRepository(BaseRepository):
    """Repository managing visual tracking events and bounding box metrics."""

    def record_tracking_events_batch(self, events: List[Dict[str, Any]]) -> int:
        """Insert a batch of tracking observation events."""
        if not events:
            return 0
        query = """
            INSERT INTO tracking_events (
                session_id, track_id, timestamp, bbox_x, bbox_y, bbox_w, bbox_h, confidence, status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
        """
        rows = [
            (
                e["session_id"],
                e["track_id"],
                float(e["timestamp"]),
                float(e["bbox_x"]),
                float(e["bbox_y"]),
                float(e["bbox_w"]),
                float(e["bbox_h"]),
                float(e["confidence"]),
                e.get("status", "active"),
            )
            for e in events
        ]
        return self.execute_batch(query, rows)

    def get_tracking_events(self, session_id: str, track_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """Retrieve tracking events for a session, optionally filtered by track ID."""
        if track_id is not None:
            query = "SELECT * FROM tracking_events WHERE session_id = ? AND track_id = ? ORDER BY timestamp ASC;"
            return self.fetch_all(query, (session_id, track_id))
        query = "SELECT * FROM tracking_events WHERE session_id = ? ORDER BY timestamp ASC;"
        return self.fetch_all(query, (session_id,))


class AudioRepository(BaseRepository):
    """Repository handling acoustic feature window metrics."""

    def record_audio_metrics_batch(self, session_id: str, metrics: List[Dict[str, Any]]) -> int:
        """Insert a batch of audio analysis window metrics."""
        if not metrics:
            return 0
        query = """
            INSERT INTO audio_metrics (
                session_id, timestamp, window_start, window_end, rms_energy,
                zero_crossing_rate, activity_detected, noise_level
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?);
        """

        def _resolve_timestamp(m: Dict[str, Any]) -> float:
            ts = m.get("timestamp")
            if isinstance(ts, (int, float)):
                return float(ts)
            try:
                return float(ts)
            except (ValueError, TypeError):
                return float(m.get("window_end", 0.0))

        rows = [
            (
                session_id,
                _resolve_timestamp(m),
                float(m["window_start"]),
                float(m["window_end"]),
                float(m["rms_energy"]),
                float(m["zero_crossing_rate"]),
                1 if m.get("activity_detected", False) else 0,
                m.get("noise_level", "Normal"),
            )
            for m in metrics
        ]
        return self.execute_batch(query, rows)

    def get_audio_metrics(self, session_id: str) -> List[Dict[str, Any]]:
        """Retrieve chronological audio metrics for a session."""
        query = "SELECT * FROM audio_metrics WHERE session_id = ? ORDER BY window_start ASC;"
        return self.fetch_all(query, (session_id,))


class FusionRepository(BaseRepository):
    """Repository handling synchronized multimodal timeline and activity scores."""

    def record_fusion_scores_batch(self, session_id: str, scores: List[Dict[str, Any]]) -> int:
        """Insert a batch of multimodal fusion window scores."""
        if not scores:
            return 0
        query = """
            INSERT INTO fusion_scores (
                session_id, window_start, window_end, visual_presence,
                audio_activity, movement_level, activity_score, confidence, label
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
        """
        rows = [
            (
                session_id,
                float(s["window_start"]),
                float(s["window_end"]),
                float(s.get("visual_presence", s.get("visual_weight", 0.0))),
                float(s.get("audio_activity", s.get("audio_weight", 0.0))),
                float(s.get("movement_level", s.get("movement_weight", 0.0))),
                float(s.get("activity_score", s.get("fusion_score", 0.0))),
                float(s.get("confidence", 1.0)),
                s.get("label", "Normal"),
            )
            for s in scores
        ]
        return self.execute_batch(query, rows)

    def get_fusion_scores(self, session_id: str) -> List[Dict[str, Any]]:
        """Retrieve chronological multimodal fusion scores for a session."""
        query = "SELECT * FROM fusion_scores WHERE session_id = ? ORDER BY window_start ASC;"
        return self.fetch_all(query, (session_id,))


class RecommendationRepository(BaseRepository):
    """Repository handling generated pedagogical recommendations."""

    def record_recommendations_batch(self, session_id: str, recs: List[Dict[str, Any]]) -> int:
        """Insert a batch of generated recommendations with supporting metrics."""
        if not recs:
            return 0
        query = """
            INSERT INTO recommendations (
                id, session_id, timestamp, condition, explanation,
                suggestion, confidence, rule_source, priority, supporting_metrics
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                explanation = excluded.explanation,
                suggestion = excluded.suggestion,
                confidence = excluded.confidence,
                priority = excluded.priority,
                supporting_metrics = excluded.supporting_metrics;
        """
        rows = [
            (
                r.get("id") or r.get("recommendation_id") or f"rec-{session_id}-{i}",
                session_id,
                float(r.get("timestamp", 0.0)),
                r.get("condition", r.get("title", "Condition")),
                r.get("explanation", r.get("description", "Explanation")),
                r.get("suggestion", r.get("description", "Suggestion")),
                str(r.get("confidence", "Medium")),
                r.get("rule_source", "general"),
                r.get("priority", "Medium"),
                json.dumps(r.get("supporting_metrics", {})),
            )
            for i, r in enumerate(recs)
        ]
        return self.execute_batch(query, rows)

    def get_recommendations(
        self,
        session_id: str,
        priority: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """Retrieve recommendations for a session, optionally filtered by priority."""
        query = "SELECT * FROM recommendations WHERE session_id = ?"
        params: List[Any] = [session_id]
        if priority:
            query += " AND priority = ?"
            params.append(priority)
        query += " ORDER BY timestamp ASC"
        if limit:
            query += " LIMIT ?"
            params.append(limit)

        rows = self.fetch_all(query, tuple(params))
        for r in rows:
            if "supporting_metrics" in r and isinstance(r["supporting_metrics"], str):
                try:
                    r["supporting_metrics"] = json.loads(r["supporting_metrics"])
                except Exception:
                    r["supporting_metrics"] = {}
        return rows
