"""Tests for core schemas, exceptions, domain events, and subsystem interfaces."""

import pytest
from observox.core.exceptions import (
    ObservoxError,
    ModelNotFoundError,
    MediaProcessingError,
    AudioExtractionError,
    SessionNotFoundError,
    DatabaseError,
    ConfigurationError,
    ValidationError,
)
from observox.core.schemas import (
    Session,
    SessionStatus,
    Participant,
    AttendanceRecord,
    AttendanceStatus,
    TrackingEvent,
    AudioMetric,
    NoiseLevel,
    FusionMetric,
    Recommendation,
    RecommendationPriority,
)
from observox.core.events import (
    DomainEvent,
    SessionStateChanged,
    TrackingBatchRecorded,
    RecommendationGenerated,
)
from observox.core.interfaces import (
    IFaceDetector,
    IFaceTracker,
    IAttendanceEngine,
    IAudioAnalyzer,
    IMultimodalSynchronizer,
    IFusionEngine,
    IRecommendationEngine,
    ISessionRepository,
    IAttendanceRepository,
)


def test_domain_exceptions_hierarchy() -> None:
    """Verify all domain exceptions inherit from ObservoxError."""
    assert issubclass(ModelNotFoundError, ObservoxError)
    assert issubclass(MediaProcessingError, ObservoxError)
    assert issubclass(AudioExtractionError, ObservoxError)
    assert issubclass(SessionNotFoundError, ObservoxError)
    assert issubclass(DatabaseError, ObservoxError)
    assert issubclass(ConfigurationError, ObservoxError)
    assert issubclass(ValidationError, ObservoxError)

    err = ModelNotFoundError("Model path does not exist: test.task")
    assert "test.task" in str(err)
    assert isinstance(err, ObservoxError)


def test_schema_instantiation_and_serialization() -> None:
    """Verify dataclasses serialize cleanly to dictionaries."""
    sess = Session(
        id="test-sess-001",
        title="Physics Lecture",
        start_time="2026-11-02T10:00:00Z",
        status=SessionStatus.ACTIVE.value,
    )
    sess_dict = sess.to_dict()
    assert sess_dict["id"] == "test-sess-001"
    assert sess_dict["status"] == "active"

    part = Participant(
        id=1,
        session_id="test-sess-001",
        track_id=101,
        roster_name="Alice Smith",
    )
    assert part.to_dict()["roster_name"] == "Alice Smith"

    att = AttendanceRecord(
        id=1,
        session_id="test-sess-001",
        participant_id=1,
        track_id=101,
        status=AttendanceStatus.PRESENT.value,
        presence_duration_seconds=120.0,
        presence_percentage=95.0,
    )
    assert att.to_dict()["presence_percentage"] == 95.0

    track = TrackingEvent(
        id=1,
        session_id="test-sess-001",
        track_id=101,
        timestamp=2.5,
        bbox_x=10.0,
        bbox_y=20.0,
        bbox_w=50.0,
        bbox_h=50.0,
        confidence=0.92,
    )
    assert track.to_dict()["confidence"] == 0.92

    audio = AudioMetric(
        id=1,
        session_id="test-sess-001",
        timestamp=5.0,
        window_start=0.0,
        window_end=5.0,
        rms_energy=0.045,
        zero_crossing_rate=0.12,
        activity_detected=True,
        noise_level=NoiseLevel.MODERATE.value,
    )
    assert audio.to_dict()["activity_detected"] is True

    fusion = FusionMetric(
        id=1,
        session_id="test-sess-001",
        window_start=0.0,
        window_end=5.0,
        visual_presence=0.8,
        audio_activity=0.6,
        movement_level=0.3,
        activity_score=68.5,
        confidence=0.85,
        label="Moderate Activity",
    )
    assert fusion.to_dict()["activity_score"] == 68.5

    rec = Recommendation(
        id="rec-001",
        session_id="test-sess-001",
        timestamp=60.0,
        condition="Prolonged Silence",
        explanation="No active voice detected",
        suggestion="Prompt students with an inquiry question",
        confidence="High",
        rule_source="ProlongedSilenceRule",
        priority=RecommendationPriority.INFO.value,
    )
    assert rec.to_dict()["priority"] == "Info"


def test_domain_events() -> None:
    """Verify domain events capture relevant state transitions."""
    evt = SessionStateChanged(
        session_id="sess-100",
        old_status=SessionStatus.ACTIVE.value,
        new_status=SessionStatus.COMPLETED.value,
        timestamp="2026-11-02T12:00:00Z",
    )
    assert isinstance(evt, DomainEvent)
    assert evt.session_id == "sess-100"
    assert evt.new_status == "completed"

    batch_evt = TrackingBatchRecorded(
        session_id="sess-100",
        event_count=3,
    )
    assert batch_evt.event_count == 3


def test_interfaces_cannot_be_instantiated_directly() -> None:
    """Verify abstract interfaces enforce implementation."""
    for iface in [
        IFaceDetector,
        IFaceTracker,
        IAttendanceEngine,
        IAudioAnalyzer,
        IMultimodalSynchronizer,
        IFusionEngine,
        IRecommendationEngine,
        ISessionRepository,
        IAttendanceRepository,
    ]:
        with pytest.raises(TypeError):
            iface()  # Can't instantiate abstract class with abstract methods
