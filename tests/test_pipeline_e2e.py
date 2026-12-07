"""End-to-End Multimodal Classroom Processing Pipeline Integration Test.

Executes a complete simulated classroom observation session from raw multi-frame
video & acoustic waveform ingestion through face detection, ByteTrack tracking,
VAD extraction, temporal fusion, ML classification, recommendation generation,
relational persistence, and export artifact generation.
"""

from __future__ import annotations

import json
from typing import List
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

from observox.agent.recommendation_engine import TeachingRecommendationEngine
from observox.audio.analyzer import AudioAnalyzer
from observox.config.settings import get_config
from observox.core.schemas.attendance import AttendanceStatus
from observox.core.schemas.fusion import SynchronizedWindow, WindowActivityScore
from observox.core.schemas.session import SessionStatus
from observox.core.schemas.vision import FaceBoundingBox, RawDetection
from observox.database.migrations.runner import MigrationRunner
from observox.database.repository import DatabaseManager
from observox.fusion.feature_fusion import MultimodalFusionEngine
from observox.fusion.synchronizer import MultimodalSynchronizer
from observox.intelligence.dataset import SyntheticClassroomDatasetGenerator
from observox.intelligence.feature_engineering import MultimodalFeaturePipeline
from observox.intelligence.models.classifiers import MultimodalActivityClassifier
from observox.vision.tracker import AnonymousFaceTracker


@pytest.fixture
def test_db_manager(tmp_path: Path) -> DatabaseManager:
    db_file = tmp_path / "e2e_pipeline.db"
    runner = MigrationRunner(db_file)
    runner.apply_all()
    return DatabaseManager(db_file)


def test_full_classroom_session_pipeline_e2e(test_db_manager: DatabaseManager, tmp_path: Path) -> None:
    """Execute complete end-to-end multi-stage pipeline run."""
    session_id = "sess-e2e-2026"
    course_name = "CS-401 Advanced Multimodal Systems"
    instructor = "Dr. Jane Doe"

    # Step 1: Session Initialization
    sess = test_db_manager.create_session(session_id, course_name, owner_id=instructor)
    assert sess["session_id"] == session_id
    test_db_manager.update_session_status(session_id, "active")

    # Step 2: Vision Pipeline Simulation (30 frames, 2 participants)
    tracker = AnonymousFaceTracker(iou_threshold=0.3, max_inactive_frames=15)
    tracking_batch = []

    for frame_idx in range(30):
        t = frame_idx * 0.1  # 10 fps
        dets = [
            RawDetection(
                bbox=FaceBoundingBox(x=100 + frame_idx, y=120, w=60, h=60),
                confidence=0.92,
                timestamp=t,
            ),
            RawDetection(
                bbox=FaceBoundingBox(x=300, y=140 + frame_idx, w=55, h=55),
                confidence=0.88,
                timestamp=t,
            ),
        ]
        res = tracker.update(dets, timestamp=t)
        for trk in res.active_tracks:
            tracking_batch.append({
                "session_id": session_id,
                "track_id": trk.track_id,
                "timestamp": t,
                "bbox_x": float(trk.bbox.x),
                "bbox_y": float(trk.bbox.y),
                "bbox_w": float(trk.bbox.w),
                "bbox_h": float(trk.bbox.h),
                "confidence": trk.confidence,
                "status": trk.status,
            })

    test_db_manager.record_tracking_events_batch(tracking_batch)

    # Finalize attendance
    final_tracks = tracker.get_tracks()
    assert len(final_tracks) == 2
    for trk in final_tracks:
        duration = trk.last_seen - trk.first_seen
        test_db_manager.record_attendance(
            session_id=session_id,
            track_id=trk.track_id,
            status="Present",
            first_seen=trk.first_seen,
            last_seen=trk.last_seen,
            presence_duration_seconds=duration,
            presence_percentage=100.0,
        )

    # Step 3: Audio Pipeline Simulation (3 seconds, 16kHz)
    sr = 16000
    t_audio = np.linspace(0, 3.0, 3 * sr, endpoint=False)
    audio_waveform = (0.3 * np.sin(2 * np.pi * 440 * t_audio)).astype(np.float32)
    audio_analyzer = AudioAnalyzer(window_duration_seconds=1.0)
    audio_report = audio_analyzer.analyze_audio_signal(audio_waveform, sample_rate=sr)

    audio_metrics_batch = []
    for win in audio_report.metrics:
        audio_metrics_batch.append({
            "timestamp": win.window_start,
            "window_start": win.window_start,
            "window_end": win.window_end,
            "rms_energy": win.rms_energy,
            "zero_crossing_rate": win.zero_crossing_rate,
            "activity_detected": win.activity_detected,
            "noise_level": win.noise_level,
        })
    test_db_manager.record_audio_metrics_batch(session_id, audio_metrics_batch)

    # Step 4: Multimodal Synchronization & Fusion
    sync = MultimodalSynchronizer(window_duration_seconds=1.0)
    windows = sync.synchronize_streams(
        session_duration_seconds=3.0,
        tracking_events=tracking_batch,
        audio_metrics=audio_metrics_batch,
    )
    assert len(windows) >= 1

    fusion_engine = MultimodalFusionEngine()
    window_scores: List[WindowActivityScore] = []
    fusion_batch = []
    for win in windows:
        score = fusion_engine.score_window(win)
        window_scores.append(score)
        fusion_batch.append({
            "window_index": win.window_index,
            "timestamp": win.window_start,
            "window_start": win.window_start,
            "window_end": win.window_end,
            "fusion_score": score.activity_score,
            "activity_score": score.activity_score,
            "confidence": score.confidence,
            "visual_weight": score.visual_contribution,
            "audio_weight": score.audio_contribution,
            "movement_weight": score.movement_contribution,
            "label": score.label,
            "strategy": "confidence_aware",
        })
    test_db_manager.record_fusion_scores_batch(session_id, fusion_batch)

    # Step 5: Machine Learning Classification
    feature_pipeline = MultimodalFeaturePipeline()
    gen = SyntheticClassroomDatasetGenerator(seed=42)
    synth_df = gen.generate_dataset(num_sessions=5, windows_per_session=10)
    X_synth = feature_pipeline.fit_transform(synth_df)
    target_col = "target_pattern" if "target_pattern" in synth_df.columns else "activity_pattern"

    clf = MultimodalActivityClassifier(model_type="random_forest", random_state=42)
    clf.fit(X_synth, synth_df[target_col].values)

    test_samples = X_synth[: len(windows)]
    preds = clf.predict(test_samples)
    assert len(preds) == len(windows)

    # Step 6: Context-Aware Recommendation Engine
    rec_engine = TeachingRecommendationEngine(session_type="lecture")
    recs = rec_engine.evaluate_timeline(session_id, window_scores)
    rec_batch = [
        {
            "recommendation_id": r.id,
            "rule_source": r.rule_source,
            "condition": r.condition,
            "explanation": r.explanation,
            "suggestion": r.suggestion,
            "priority": str(r.priority),
            "timestamp": r.timestamp,
        }
        for r in recs
    ]
    test_db_manager.record_recommendations_batch(session_id, rec_batch)

    # Step 7: Finalize Session & Export
    test_db_manager.update_session_status(session_id, "completed")
    overview = test_db_manager.count_overview_stats()
    assert overview["total_sessions"] == 1
    assert overview["total_attendance_records"] == 2

    csv_path = tmp_path / "exports" / f"{session_id}_attendance.csv"
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    exported_csv = test_db_manager.export_attendance_to_csv(session_id, csv_path)
    assert exported_csv.exists()
    assert exported_csv.stat().st_size > 0
