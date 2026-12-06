"""Multimodal processing coordinator service."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import numpy as np

from observox.agent.recommendation_engine import TeachingRecommendationEngine
from observox.audio.analyzer import AudioAnalyzer
from observox.audio.capture import AudioSourceLoader
from observox.config.logging_config import get_logger
from observox.config.settings import AppConfig, get_config
from observox.core.schemas.fusion import SessionActivityReport, SynchronizedWindow
from observox.core.schemas.recommendation import Recommendation
from observox.core.schemas.vision import TrackingFrameResult
from observox.database.repository import DatabaseManager
from observox.fusion.feature_fusion import MultimodalFusionEngine
from observox.fusion.synchronizer import MultimodalSynchronizer
from observox.vision.detector import FaceDetectorWrapper
from observox.vision.presence import PresenceAttendanceEngine
from observox.vision.tracker import AnonymousFaceTracker

logger = get_logger("observox.services.processing")


class ProcessingService:
    """Coordinates video ingestion, audio extraction, synchronization, fusion scoring, and recommendations."""

    def __init__(
        self,
        db: DatabaseManager,
        config: Optional[AppConfig] = None,
    ) -> None:
        self.db = db
        self.config = config or get_config()

        self.synchronizer = MultimodalSynchronizer(
            window_duration_seconds=self.config.fusion.window_duration_seconds
        )
        self.fusion_engine = MultimodalFusionEngine(
            weight_visual_presence=self.config.fusion.weight_visual_presence,
            weight_audio_activity=self.config.fusion.weight_audio_activity,
            weight_movement=self.config.fusion.weight_movement,
            low_activity_threshold=self.config.fusion.low_activity_threshold,
            high_activity_threshold=self.config.fusion.high_activity_threshold,
        )
        self.recommendation_engine = TeachingRecommendationEngine(config=self.config.agent)
        self.attendance_engine = PresenceAttendanceEngine(
            min_presence_percentage=self.config.attendance.min_presence_percentage,
            min_presence_duration_seconds=self.config.attendance.min_presence_duration_seconds,
            max_disappearance_seconds=self.config.attendance.max_disappearance_seconds,
        )
        self.audio_analyzer = AudioAnalyzer(
            sample_rate=self.config.audio.sample_rate,
            window_duration_seconds=self.config.audio.window_duration_seconds,
            rms_activity_threshold=self.config.audio.rms_activity_threshold,
            zcr_activity_threshold=self.config.audio.zcr_activity_threshold,
        )

    def process_and_persist_multimodal_timeline(
        self,
        session_id: str,
        duration_seconds: float,
        tracking_events: List[Dict[str, Any]],
        audio_metrics: List[Dict[str, Any]],
    ) -> Tuple[List[SynchronizedWindow], SessionActivityReport, List[Recommendation]]:
        """Synchronize events, evaluate fusion scores, generate teaching advice, and persist to SQLite.

        Args:
            session_id: Target session identifier.
            duration_seconds: Session total duration.
            tracking_events: Raw tracking events list.
            audio_metrics: Audio metrics windows list.

        Returns:
            Tuple: (synchronized_windows, activity_report, recommendations)
        """
        logger.info(
            "Processing multimodal timeline for session %s (Duration: %.1fs, Vision events: %d, Audio windows: %d)",
            session_id, duration_seconds, len(tracking_events), len(audio_metrics)
        )

        # 1. Synchronize into discrete windows
        windows = self.synchronizer.synchronize_streams(
            session_duration_seconds=duration_seconds,
            tracking_events=tracking_events,
            audio_metrics=audio_metrics,
        )

        # 2. Score session
        activity_report = self.fusion_engine.score_session(windows)

        # 3. Persist fusion scores into SQLite
        score_dicts = [s.to_dict() for s in activity_report.window_scores]
        self.db.record_fusion_scores_batch(session_id, score_dicts)

        # 4. Evaluate teaching recommendations
        recommendations = self.recommendation_engine.evaluate_timeline(
            session_id=session_id,
            timeline=activity_report.window_scores,
        )

        # 5. Persist recommendations into SQLite
        rec_dicts = [r.to_dict() for r in recommendations]
        self.db.record_recommendations_batch(session_id, rec_dicts)

        logger.info(
            "Successfully evaluated session %s: %d windows, score: %.1f, %d recommendations generated",
            session_id, len(windows), activity_report.mean_activity_score, len(recommendations)
        )

        return windows, activity_report, recommendations

    def extract_and_analyze_video_audio(
        self,
        session_id: str,
        video_path: Path | str,
    ) -> List[Dict[str, Any]]:
        """Extract audio track from video file and compute acoustic window metrics.

        Args:
            session_id: Session identifier.
            video_path: Path to video file.

        Returns:
            List[Dict[str, Any]]: Analyzed audio metrics dictionaries.
        """
        try:
            signal, sr = AudioSourceLoader.load_audio(video_path, target_sr=self.config.audio.sample_rate)
            report = self.audio_analyzer.analyze_audio_signal(signal, sample_rate=sr)

            metrics_dicts = [m.to_dict() for m in report.metrics]
            self.db.record_audio_metrics_batch(session_id, metrics_dicts)
            logger.info("Extracted and recorded %d audio metrics for session %s", len(metrics_dicts), session_id)
            return metrics_dicts
        except Exception as exc:
            logger.warning("Could not extract/analyze audio from video %s: %s", video_path, exc)
            return []

