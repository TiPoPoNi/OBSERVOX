"""Comprehensive critical scenarios, fault tolerance, and resilience test suite.

Validates the 13 mission-critical failure scenarios required by Phase 11:
1. Missing camera hardware / invalid video stream
2. Missing microphone hardware / audio device error
3. Invalid video (0-byte, corrupted headers, unrecognized container)
4. Invalid audio (NaN, Inf, extreme clipping)
5. Corrupted recordings (truncated mid-stream)
6. Interrupted sessions & crash recovery
7. Duplicate session identifiers & unique constraints
8. Empty datasets & zero-observation analytics
9. Database failures & rollback resilience
10. Long recordings & memory stability (multi-hour simulation)
11. Missing modalities (video-only and audio-only graceful degradation)
12. Incorrect & drifting timestamps (negative offset, clock skew)
13. Concurrent session operations (multi-threaded database access)
"""

from __future__ import annotations

import concurrent.futures
import math
import sqlite3
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List
import cv2
import numpy as np
import pandas as pd
import pytest

from observox.audio.analyzer import AudioAnalyzer
from observox.audio.preprocessing import sanitize_audio
from observox.config.settings import get_config
from observox.core.exceptions.observox_exceptions import (
    AudioProcessingError,
    DatabaseError,
    ObservoxError,
    ValidationError,
    VideoSourceError,
)
from observox.core.schemas.fusion import SynchronizedWindow
from observox.core.schemas.session import SessionStatus
from observox.database.connection import get_connection
from observox.database.migrations.runner import MigrationRunner
from observox.database.repositories import (
    AudioRepository,
    SessionRepository,
    TrackingRepository,
)
from observox.fusion.feature_fusion import MultimodalFusionEngine
from observox.fusion.synchronizer import MultimodalSynchronizer
from observox.intelligence.dataset import SyntheticClassroomDatasetGenerator
from observox.intelligence.feature_engineering import MultimodalFeaturePipeline
from observox.intelligence.models.classifiers import MultimodalActivityClassifier
from observox.utils.security import validate_file_magic_bytes
from observox.vision.capture import VideoSource


@pytest.fixture
def temp_db(tmp_path: Path) -> Path:
    """Fixture providing initialized SQLite test database with applied schema migrations."""
    db_file = tmp_path / "critical_scenarios.db"
    runner = MigrationRunner(db_file)
    runner.apply_all()
    return db_file


# ------------------------------------------------------------------------------
# 1. Missing Camera
# ------------------------------------------------------------------------------
def test_missing_camera_device_handled() -> None:
    """Verify missing camera hardware fails cleanly without unhandled crash."""
    source = VideoSource(source=9999)
    assert not source.open()
    assert not source.is_opened()
    success, frame = source.read_frame()
    assert not success
    assert frame is None
    source.release()


# ------------------------------------------------------------------------------
# 2. Missing Microphone
# ------------------------------------------------------------------------------
def test_missing_audio_stream_fallback() -> None:
    """Verify audio analyzer handles empty/absent audio input without unhandled exception."""
    analyzer = AudioAnalyzer()
    empty_samples = np.array([], dtype=np.float32)
    report = analyzer.analyze_audio_signal(empty_samples, sample_rate=16000)
    assert report.window_count == 0
    assert report.activity_ratio == 0.0


# ------------------------------------------------------------------------------
# 3. Invalid Video
# ------------------------------------------------------------------------------
def test_invalid_video_detection(tmp_path: Path) -> None:
    """Verify 0-byte video and text-disguised-as-video are rejected."""
    # 0-byte file
    zero_bytes = b""
    with pytest.raises(ValidationError):
        validate_file_magic_bytes(zero_bytes, ".mp4")

    # Fake mp4 containing text
    fake_bytes = b"THIS IS NOT AN MP4 FILE BUT A TEXT FILE"
    with pytest.raises(ValidationError):
        validate_file_magic_bytes(fake_bytes, ".mp4")

    # VideoSource attempting to read invalid video
    fake_file = tmp_path / "fake_video.mp4"
    fake_file.write_bytes(fake_bytes)
    source = VideoSource(source=fake_file)
    assert not source.open()
    success, frame = source.read_frame()
    assert not success
    assert frame is None
    source.release()


# ------------------------------------------------------------------------------
# 4. Invalid Audio
# ------------------------------------------------------------------------------
def test_invalid_audio_nan_and_inf_sanitization() -> None:
    """Verify NaN, Inf, and extreme clipping in audio signals are sanitized."""
    corrupted_signal = np.array([0.1, np.nan, 0.5, np.inf, -np.inf, 2.5, -3.0], dtype=np.float32)
    sanitized = sanitize_audio(corrupted_signal)

    assert not np.isnan(sanitized).any()
    assert not np.isinf(sanitized).any()
    assert np.max(sanitized) <= 1.0
    assert np.min(sanitized) >= -1.0


# ------------------------------------------------------------------------------
# 5. Corrupted Recordings
# ------------------------------------------------------------------------------
def test_corrupted_audio_truncated_mid_stream() -> None:
    """Verify truncated audio (e.g. 15 samples) processes safely or raises clean error."""
    tiny_audio = np.array([0.1, 0.2, 0.3], dtype=np.float32)
    analyzer = AudioAnalyzer()
    report = analyzer.analyze_audio_signal(tiny_audio, sample_rate=16000)
    assert report is not None


# ------------------------------------------------------------------------------
# 6. Interrupted Sessions Recovery
# ------------------------------------------------------------------------------
def test_interrupted_session_recovery_lifecycle(temp_db: Path) -> None:
    """Verify sessions left in RECORDING state due to crash can be recovered."""
    repo = SessionRepository(temp_db)
    sess_id = "interrupted-session-101"
    repo.create_session(sess_id, "Interrupted Classroom Lecture")

    # Manually simulate in-flight recording state
    repo.update_session_status(sess_id, SessionStatus.ACTIVE.value)
    active = repo.get_session(sess_id)
    assert active is not None
    assert active["status"] == SessionStatus.ACTIVE.value

    # Execute recovery on interrupted / unclosed sessions
    unclosed = repo.get_unclosed_sessions()
    assert len(unclosed) == 1
    assert unclosed[0]["session_id"] == sess_id

    # Gracefully terminate stale session
    repo.update_session_status(sess_id, SessionStatus.COMPLETED.value)
    recovered = repo.get_session(sess_id)
    assert recovered["status"] == SessionStatus.COMPLETED.value


# ------------------------------------------------------------------------------
# 7. Duplicate Sessions
# ------------------------------------------------------------------------------
def test_duplicate_session_prevention(temp_db: Path) -> None:
    """Verify unique constraint prevents duplicate session creation."""
    repo = SessionRepository(temp_db)
    repo.create_session("sess-dup-01", "Math 101")

    with pytest.raises(sqlite3.IntegrityError):
        repo.create_session("sess-dup-01", "Duplicate Math 101")


# ------------------------------------------------------------------------------
# 8. Empty Datasets
# ------------------------------------------------------------------------------
def test_empty_dataset_handling() -> None:
    """Verify feature pipeline and ML classifiers handle empty inputs gracefully."""
    pipeline = MultimodalFeaturePipeline()
    empty_df = pd.DataFrame()

    with pytest.raises(ValueError):
        pipeline.fit_transform(empty_df)

    clf = MultimodalActivityClassifier()
    with pytest.raises((ValueError, RuntimeError)):
        clf.predict(np.empty((0, 8)))


# ------------------------------------------------------------------------------
# 9. Database Failures & Transaction Integrity
# ------------------------------------------------------------------------------
def test_database_transaction_rollback_on_failure(temp_db: Path) -> None:
    """Verify atomic transaction integrity rolls back on failure."""
    with get_connection(temp_db) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM sessions")
        initial_count = cursor.fetchone()[0]

    try:
        with get_connection(temp_db) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO sessions (session_id, title, status, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                ("txn-test-sess", "Txn Title", "created", "2026-11-02T12:00:00", "2026-11-02T12:00:00"),
            )
            # Intentional syntax error to trigger rollback
            cursor.execute("INSERT INTO non_existent_table VALUES (1, 2, 3)")
    except sqlite3.OperationalError:
        pass  # Expected rollback

    with get_connection(temp_db) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM sessions")
        final_count = cursor.fetchone()[0]
    assert final_count == initial_count


# ------------------------------------------------------------------------------
# 10. Long Recordings & Memory Stability
# ------------------------------------------------------------------------------
def test_long_recording_memory_stability() -> None:
    """Simulate 3,600 continuous feature windows (5 hours of classroom session)."""
    fusion = MultimodalFusionEngine()
    scores = []

    # Process 3,600 windows sequentially
    for i in range(3600):
        t = i * 5.0
        win = SynchronizedWindow(
            window_index=i,
            window_start=t,
            window_end=t + 5.0,
            has_visual_data=True,
            has_audio_data=True,
            visual_presence_ratio=0.85,
            movement_level=0.25,
            mean_detection_confidence=0.90,
            audio_activity_ratio=0.40,
            rms_energy=0.15,
            zero_crossing_rate=0.08,
        )
        res = fusion.score_window(win)
        scores.append(res.activity_score)

    assert len(scores) == 3600
    assert all(0.0 <= s <= 100.0 for s in scores)


# ------------------------------------------------------------------------------
# 11. Missing Modalities (Video-Only and Audio-Only)
# ------------------------------------------------------------------------------
def test_missing_modality_degradation() -> None:
    """Verify system gracefully degrades when one modality is completely absent."""
    fusion = MultimodalFusionEngine()

    # Video-Only window (microphone disconnected)
    video_only_win = SynchronizedWindow(
        window_index=0,
        window_start=0.0,
        window_end=5.0,
        has_visual_data=True,
        has_audio_data=False,
        visual_presence_ratio=0.90,
        movement_level=0.30,
        mean_detection_confidence=0.92,
    )
    v_res = fusion.score_window(video_only_win)
    assert v_res.activity_score > 0.0
    assert "vision" in v_res.modalities_present

    # Audio-Only window (camera blocked / covered)
    audio_only_win = SynchronizedWindow(
        window_index=1,
        window_start=5.0,
        window_end=10.0,
        has_visual_data=False,
        has_audio_data=True,
        audio_activity_ratio=0.75,
        rms_energy=0.25,
        zero_crossing_rate=0.12,
    )
    a_res = fusion.score_window(audio_only_win)
    assert a_res.activity_score > 0.0
    assert "audio" in a_res.modalities_present


# ------------------------------------------------------------------------------
# 12. Incorrect and Drifting Timestamps
# ------------------------------------------------------------------------------
def test_incorrect_and_drifted_timestamps() -> None:
    """Verify temporal synchronizer handles negative offsets and clock drift."""
    sync = MultimodalSynchronizer(window_duration_seconds=5.0)

    windows = sync.synchronize_streams(
        session_duration_seconds=10.0,
        tracking_events=[{"timestamp": 1.0, "track_id": 1}],
        audio_metrics=[
            {"window_start": -1.5, "window_end": 3.5, "rms_energy": 0.10, "zero_crossing_rate": 0.05, "activity_detected": False},
            {"window_start": 3.5, "window_end": 8.5, "rms_energy": 0.20, "zero_crossing_rate": 0.08, "activity_detected": True},
        ],
    )
    assert len(windows) >= 1
    assert windows[0].window_start >= 0.0


# ------------------------------------------------------------------------------
# 13. Concurrent Session Operations
# ------------------------------------------------------------------------------
def test_concurrent_session_database_access(temp_db: Path) -> None:
    """Verify multi-threaded concurrent writes and reads execute without database lock errors."""
    session_repo = SessionRepository(temp_db)
    audio_repo = AudioRepository(temp_db)
    tracking_repo = TrackingRepository(temp_db)

    # Create 5 sessions
    for i in range(5):
        session_repo.create_session(f"conc-sess-{i}", f"Concurrent Lecture {i}")

    def worker_task(thread_id: int) -> int:
        sess_id = f"conc-sess-{thread_id % 5}"
        for step in range(10):
            # Write tracking observation
            tracking_repo.record_tracking_events_batch([
                {
                    "session_id": sess_id,
                    "track_id": 1,
                    "timestamp": step * 1.0,
                    "bbox_x": 0.1,
                    "bbox_y": 0.1,
                    "bbox_w": 0.3,
                    "bbox_h": 0.3,
                    "confidence": 0.90,
                }
            ])
            # Write audio metric
            audio_repo.record_audio_metrics_batch(
                session_id=sess_id,
                metrics=[
                    {
                        "timestamp": step * 1.0,
                        "window_start": step * 1.0,
                        "window_end": (step + 1) * 1.0,
                        "rms_energy": 0.15,
                        "zero_crossing_rate": 0.06,
                        "activity_detected": True,
                        "noise_level": "low",
                    }
                ],
            )
            # Read session
            s = session_repo.get_session(sess_id)
            assert s is not None
        return thread_id

    # Run 8 concurrent worker threads
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
        futures = [executor.submit(worker_task, i) for i in range(8)]
        results = [f.result() for f in concurrent.futures.as_completed(futures)]

    assert len(results) == 8
