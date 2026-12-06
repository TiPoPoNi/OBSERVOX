"""Unit tests for Observox Service layer: SessionService, ProcessingService, and ExportService."""

from pathlib import Path
import pytest

from observox.config.settings import get_config
from observox.core.schemas.session import SessionStatus
from observox.database.models import init_db
from observox.database.repository import DatabaseManager
from observox.services.export_service import ExportService
from observox.services.processing_service import ProcessingService
from observox.services.session_service import SessionService


@pytest.fixture
def service_context(tmp_path: Path):
    """Provide initialized DatabaseManager, AppConfig, and service instances."""
    db_file = tmp_path / "test_services.db"
    init_db(db_file)
    db = DatabaseManager(db_file)
    config = get_config()
    session_service = SessionService(db)
    processing_service = ProcessingService(db, config)
    export_service = ExportService(db)
    return db, config, session_service, processing_service, export_service


def test_session_service_lifecycle(service_context) -> None:
    """Verify session lifecycle state machine in SessionService."""
    db, config, session_service, _, _ = service_context

    # 1. Start Session
    session_id = session_service.start_session("Service Lifecycle Test")
    sess = session_service.get_session(session_id)
    assert sess["status"] == SessionStatus.CREATED.value or sess["status"] == SessionStatus.ACTIVE.value

    # 2. Roster Mapping
    session_service.map_roster_participant(session_id, track_id=1, roster_name="Alice", student_id="S-001")
    participants = db.get_participants(session_id)
    assert len(participants) == 1
    assert participants[0]["roster_name"] == "Alice"

    # 3. Finalize Session
    track_events = {1: [1.0, 2.0, 3.0, 4.0, 5.0]}
    summary = session_service.finalize_session(
        session_id=session_id,
        title="Service Lifecycle Test",
        elapsed_seconds=10.0,
        track_events=track_events,
    )
    assert len(summary.records) == 1

    final_sess = session_service.get_session(session_id)
    assert final_sess["status"] == SessionStatus.COMPLETED.value
    assert final_sess["duration_seconds"] == pytest.approx(10.0)


def test_processing_service_and_export_service(service_context) -> None:
    """Verify end-to-end multimodal pipeline processing and CSV generation via services."""
    db, config, session_service, processing_service, export_service = service_context

    session_id = session_service.start_session("Processing & Export Test")

    # Synthetic tracking events spanning 10 seconds across 2 students
    tracking_events = [
        {"session_id": session_id, "track_id": 1, "timestamp": 1.0, "bbox_x": 50, "bbox_y": 50, "bbox_w": 60, "bbox_h": 60, "confidence": 0.9},
        {"session_id": session_id, "track_id": 2, "timestamp": 1.0, "bbox_x": 200, "bbox_y": 50, "bbox_w": 60, "bbox_h": 60, "confidence": 0.9},
        {"session_id": session_id, "track_id": 1, "timestamp": 6.0, "bbox_x": 55, "bbox_y": 50, "bbox_w": 60, "bbox_h": 60, "confidence": 0.95},
        {"session_id": session_id, "track_id": 2, "timestamp": 6.0, "bbox_x": 205, "bbox_y": 50, "bbox_w": 60, "bbox_h": 60, "confidence": 0.92},
    ]

    audio_metrics = [
        {
            "session_id": session_id,
            "timestamp": 5.0,
            "window_start": 0.0,
            "window_end": 5.0,
            "rms_energy": 0.03,
            "zero_crossing_rate": 0.1,
            "activity_detected": 1,
            "noise_level": "moderate",
        },
        {
            "session_id": session_id,
            "timestamp": 10.0,
            "window_start": 5.0,
            "window_end": 10.0,
            "rms_energy": 0.04,
            "zero_crossing_rate": 0.12,
            "activity_detected": 1,
            "noise_level": "moderate",
        },
    ]

    # Execute processing service pipeline with synchronized timeline persistence
    synced_windows, activity_report, recommendations = processing_service.process_and_persist_multimodal_timeline(
        session_id=session_id,
        duration_seconds=10.0,
        tracking_events=tracking_events,
        audio_metrics=audio_metrics,
    )

    assert len(synced_windows) >= 1
    assert activity_report.mean_activity_score >= 0.0

    # Verify database persistence
    fusion_scores = db.get_fusion_scores(session_id)
    assert len(fusion_scores) >= 1

    # Verify ExportService generates formatted CSV
    csv_text = export_service.generate_full_session_csv(session_id)
    assert "=== OBSERVOX COMPLETE CLASSROOM OBSERVATION REPORT ===" in csv_text
    assert "=== MULTIMODAL ACTIVITY TIMELINE ===" in csv_text
    assert "=== PEDAGOGICAL RECOMMENDATIONS RECORD ===" in csv_text
    assert session_id in csv_text
