"""Unit tests for Observox database repositories and transactional connection manager."""

from pathlib import Path
import pytest

from observox.core.schemas.session import SessionStatus
from observox.database.models import init_db
from observox.database.repository import (
    DatabaseManager,
    SessionRepository,
    AttendanceRepository,
    TrackingRepository,
    AudioRepository,
    FusionRepository,
    RecommendationRepository,
)


@pytest.fixture
def test_db_path(tmp_path: Path) -> Path:
    """Initialize a clean temporary SQLite database."""
    db_file = tmp_path / "test_observox.db"
    init_db(db_file)
    return db_file


def test_session_repository(test_db_path: Path) -> None:
    """Verify session repository create, read, update, and list operations."""
    repo = SessionRepository(test_db_path)

    # 1. Create
    repo.create_session("sess-1", "Math 101")
    sess = repo.get_session("sess-1")
    assert sess is not None
    assert sess["id"] == "sess-1"
    assert sess["title"] == "Math 101"
    assert sess["status"] == SessionStatus.ACTIVE.value

    # 2. Update status and duration
    repo.update_session_status("sess-1", SessionStatus.ACTIVE.value, duration_seconds=120.5)
    sess_updated = repo.get_session("sess-1")
    assert sess_updated["status"] == SessionStatus.ACTIVE.value
    assert sess_updated["duration_seconds"] == pytest.approx(120.5)

    # 3. List
    sessions = repo.list_sessions()
    assert len(sessions) == 1
    assert sessions[0]["id"] == "sess-1"


def test_attendance_and_participant_repository(test_db_path: Path) -> None:
    """Verify participant roster mapping and attendance record persistence."""
    sess_repo = SessionRepository(test_db_path)
    att_repo = AttendanceRepository(test_db_path)

    sess_repo.create_session("sess-1", "Biology Lecture")

    # Save attendance record
    att_repo.record_attendance(
        session_id="sess-1",
        track_id=1,
        status="Present",
        presence_duration_seconds=115.0,
        presence_percentage=92.5,
        first_seen=1.0,
        last_seen=120.0,
        detection_intervals=50,
    )

    # Link roster identity
    part_id = att_repo.map_roster_participant(
        session_id="sess-1",
        track_id=1,
        roster_name="Jane Doe",
        student_id="STU-992",
    )
    assert part_id is not None

    records = att_repo.get_attendance_records("sess-1")
    assert len(records) == 1
    assert records[0]["track_id"] == 1
    assert records[0]["roster_name"] == "Jane Doe"
    assert records[0]["student_id"] == "STU-992"
    assert records[0]["status"] == "Present"


def test_tracking_and_metrics_repositories(test_db_path: Path) -> None:
    """Verify tracking batch insert, audio metrics, and fusion scores."""
    sess_repo = SessionRepository(test_db_path)
    track_repo = TrackingRepository(test_db_path)
    audio_repo = AudioRepository(test_db_path)
    fusion_repo = FusionRepository(test_db_path)

    sess_repo.create_session("sess-1", "Chemistry Lab")

    # Tracking batch
    events = [
        {"session_id": "sess-1", "track_id": 1, "timestamp": 1.0, "bbox_x": 50, "bbox_y": 50, "bbox_w": 60, "bbox_h": 60, "confidence": 0.95},
        {"session_id": "sess-1", "track_id": 2, "timestamp": 1.0, "bbox_x": 150, "bbox_y": 50, "bbox_w": 60, "bbox_h": 60, "confidence": 0.91},
    ]
    track_repo.record_tracking_events_batch(events)
    history = track_repo.get_tracking_events("sess-1")
    assert len(history) == 2

    # Audio metric
    audio_metrics = [
        {
            "timestamp": 5.0,
            "window_start": 0.0,
            "window_end": 5.0,
            "rms_energy": 0.035,
            "zero_crossing_rate": 0.15,
            "activity_detected": 1,
            "noise_level": "moderate",
        }
    ]
    audio_repo.record_audio_metrics_batch("sess-1", audio_metrics)
    recorded_audio = audio_repo.get_audio_metrics("sess-1")
    assert len(recorded_audio) == 1
    assert recorded_audio[0]["rms_energy"] == pytest.approx(0.035)

    # Fusion score
    fusion_scores = [
        {
            "window_start": 0.0,
            "window_end": 5.0,
            "visual_presence": 0.9,
            "audio_activity": 0.8,
            "movement_level": 0.4,
            "activity_score": 75.0,
            "confidence": 0.88,
            "label": "High Activity",
        }
    ]
    fusion_repo.record_fusion_scores_batch("sess-1", fusion_scores)
    recorded_scores = fusion_repo.get_fusion_scores("sess-1")
    assert len(recorded_scores) == 1
    assert recorded_scores[0]["activity_score"] == pytest.approx(75.0)


def test_recommendation_repository(test_db_path: Path) -> None:
    """Verify recommendation persistence and query by session."""
    sess_repo = SessionRepository(test_db_path)
    rec_repo = RecommendationRepository(test_db_path)

    sess_repo.create_session("sess-1", "English Seminar")

    recs_batch = [
        {
            "id": "rec-101",
            "timestamp": 30.0,
            "condition": "Low Activity",
            "explanation": "Visual presence low",
            "suggestion": "Call for questions",
            "confidence": "Medium",
            "rule_source": "SustainedLowActivityRule",
            "priority": "Warning",
            "supporting_metrics": {"activity_score": 15.0},
        }
    ]
    count = rec_repo.record_recommendations_batch("sess-1", recs_batch)
    assert count == 1

    recs = rec_repo.get_recommendations("sess-1")
    assert len(recs) == 1
    assert recs[0]["condition"] == "Low Activity"
    assert recs[0]["supporting_metrics"]["activity_score"] == 15.0


def test_database_manager_facade(test_db_path: Path) -> None:
    """Verify DatabaseManager facade seamlessly coordinates underlying repositories."""
    db = DatabaseManager(test_db_path)
    db.create_session("sess-facade", "Facade Test")
    sess = db.get_session("sess-facade")
    assert sess["title"] == "Facade Test"

    stats = db.count_overview_stats()
    assert stats["total_sessions"] >= 1
