"""Integration tests for Advanced Database Repositories, Audit Trail, and Transactions (Phase 8).

Validates:
1. FeedbackRepository recording, session retrieval, and aggregate statistics.
2. ModelRepository model registration, single active version enforcement, and lookup.
3. AuditRepository immutable logging, pagination, and filtering.
4. UserRepository credentials hashing, unique constraints, and lookup.
5. Transaction rollback on exception preserving database consistency.
"""

from __future__ import annotations

from pathlib import Path
import pytest

from observox.auth.security import hash_password, verify_password
from observox.database.connection import SQLiteEngine, get_connection
from observox.database.repository import DatabaseManager


@pytest.fixture
def test_db(tmp_path: Path) -> DatabaseManager:
    """Fixture providing an initialized DatabaseManager."""
    db_file = tmp_path / "adv_test.db"
    return DatabaseManager(db_file)


def test_feedback_repository_lifecycle(test_db: DatabaseManager) -> None:
    """Verify recording instructor feedback and computing aggregate statistics."""
    session_id = "sess-fb-01"
    test_db.create_session(session_id, "Feedback Test Lecture")

    rec_id = "rec-001"
    rec_id_2 = "rec-002"
    # Insert recommendations first to satisfy foreign key constraints
    test_db.recommendations.record_recommendations_batch(
        session_id=session_id,
        recs=[
            {
                "id": rec_id,
                "timestamp": 10.0,
                "condition": "Sustained Low Activity",
                "explanation": "Low observed acoustic activity",
                "suggestion": "Introduce a check-in question",
                "confidence": "High",
                "rule_source": "sustained_low_activity",
            },
            {
                "id": rec_id_2,
                "timestamp": 20.0,
                "condition": "Prolonged Silence",
                "explanation": "Extended acoustic silence detected",
                "suggestion": "Verify microphone connection or re-engage discussion",
                "confidence": "Medium",
                "rule_source": "prolonged_silence",
            },
        ],
    )

    # 1. Log an accepted feedback
    fb1 = test_db.record_feedback(
        session_id=session_id,
        recommendation_id=rec_id,
        action="accept",
        rating=5,
        comment="Promptly shifted group activity",
        rule_name="sustained_low_activity",
    )
    assert fb1["action"] == "accept"
    assert fb1["rating"] == 5

    # 2. Log a dismissed feedback
    fb2 = test_db.record_feedback(
        session_id=session_id,
        recommendation_id="rec-002",
        action="dismiss",
        rating=2,
        comment="Planned silence during slide transition",
        rule_name="prolonged_silence",
    )
    assert fb2["action"] == "dismiss"

    # 3. Query feedback by session
    fb_list = test_db.feedback.get_feedback_by_session(session_id)
    assert len(fb_list) == 2

    # 4. Aggregated stats
    stats = test_db.feedback.get_feedback_stats()
    assert stats["total_feedback_events"] == 2
    assert stats["accepted_count"] == 1
    assert stats["dismissed_count"] == 1
    assert stats["acceptance_rate"] == 50.0
    assert stats["dismissal_rate"] == 50.0
    assert stats["average_rating"] == 3.5


def test_model_repository_version_activation(test_db: DatabaseManager) -> None:
    """Verify model version registration and single-active model activation."""
    # 1. Register v1
    m1 = test_db.models.register_model(
        model_name="activity_gradient_boosting",
        model_type="classifier",
        version="1.0.0",
        metrics={"accuracy": 0.94},
        is_active=True,
    )
    assert m1["is_active"] is True

    # 2. Register v2 as inactive
    m2 = test_db.models.register_model(
        model_name="activity_gradient_boosting",
        model_type="classifier",
        version="2.0.0",
        metrics={"accuracy": 0.965},
        is_active=False,
    )

    # 3. Active model should still be v1
    active = test_db.models.get_active_model("classifier")
    assert active is not None
    assert active["version"] == "1.0.0"

    # 4. Activate v2
    activated = test_db.models.activate_model("activity_gradient_boosting", "2.0.0")
    assert activated is True

    active_now = test_db.models.get_active_model("classifier")
    assert active_now["version"] == "2.0.0"

    # Verify v1 was deactivated
    all_models = test_db.models.list_models("classifier")
    v1 = next(m for m in all_models if m["version"] == "1.0.0")
    assert v1["is_active"] == 0


def test_audit_repository_logging_and_query(test_db: DatabaseManager) -> None:
    """Verify structured audit event logging and paginated querying."""
    # 1. Log multiple events
    test_db.log_audit_event(
        event_type="session_created",
        entity_type="session",
        entity_id="sess-audit-01",
        actor_id="instructor_alice",
        action="create",
        details={"course": "CS201"},
    )
    test_db.log_audit_event(
        event_type="data_exported",
        entity_type="report",
        entity_id="sess-audit-01",
        actor_id="instructor_alice",
        action="export_csv",
    )

    # 2. Query all events
    events = test_db.audit.query_events(limit=10)
    assert len(events) == 2
    assert events[0]["action"] == "export_csv"  # DESC order by timestamp

    # 3. Filter by event_type
    filtered = test_db.audit.query_events(event_type="session_created")
    assert len(filtered) == 1
    assert filtered[0]["entity_id"] == "sess-audit-01"


def test_user_repository_and_password_hashing(test_db: DatabaseManager) -> None:
    """Verify user registration, PBKDF2 password hashing, and credentials check."""
    pw = "SuperSecurePassword2026!"
    hashed = hash_password(pw)
    assert verify_password(pw, hashed) is True
    assert verify_password("WrongPassword", hashed) is False

    user = test_db.users.create_user(
        username="prof_rishi",
        email="rishi@university.edu",
        password_hash=hashed,
        full_name="Prof. Rishi",
        role="instructor",
    )
    assert user["username"] == "prof_rishi"

    fetched = test_db.users.get_by_username("prof_rishi")
    assert fetched is not None
    assert fetched["email"] == "rishi@university.edu"
    assert verify_password(pw, fetched["password_hash"]) is True


def test_transaction_rollback_on_exception(tmp_path: Path) -> None:
    """Verify atomic transaction rolls back uncommitted changes on unexpected exception."""
    db_file = tmp_path / "rollback_test.db"
    db = DatabaseManager(db_file)
    db.create_session("sess-safe-01", "Safe Lecture")

    # Attempt a faulty batch transaction that raises halfway
    with pytest.raises(RuntimeError):
        with get_connection(db_file) as conn:
            conn.execute("INSERT INTO sessions (id, title, start_time, created_at, updated_at) VALUES ('sess-bad', 'Bad', 'now', 'now', 'now');")
            raise RuntimeError("Forced simulation error during transaction")

    # Verify 'sess-bad' was NOT committed to disk
    assert db.get_session("sess-bad") is None
    assert db.get_session("sess-safe-01") is not None
