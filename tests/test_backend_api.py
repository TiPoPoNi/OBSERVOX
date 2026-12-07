"""Comprehensive Integration Tests for OBSERVOX FastAPI Backend (Phase 8).

Validates:
1. Health check endpoints and latency reporting.
2. Complete session lifecycle (create, list, get, patch status, safe close).
3. Pagination envelopes and query filters.
4. Attendance summaries and participant roster mappings.
5. Analytical summaries, cross-session comparisons, and longitudinal trends.
6. Multi-format report downloads (HTML, structured JSON, multi-section CSV).
7. Pedagogical recommendations and instructor feedback logging.
8. Authentication, PBKDF2 password registration, JWT token generation, and RBAC profile access.
9. Error handling envelopes (404, 422, 409) and correlation headers (X-Request-ID, X-Process-Time).
"""

from __future__ import annotations

from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from observox.analytics.reporting import generate_synthetic_demo_session
from observox.api.app import create_app
from observox.database.repository import DatabaseManager


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    """Provide a TestClient bound to an isolated temporary database with synthetic demo data."""
    db_file = tmp_path / "api_test.db"
    db = DatabaseManager(db_file)
    generate_synthetic_demo_session(db, title="[API TEST] Multimodal Interactive Seminar")

    app = create_app(db_path=db_file)
    with TestClient(app) as test_client:
        yield test_client


def test_health_check_endpoints(client: TestClient) -> None:
    """Verify /health and /api/v1/health return ok status, database latency, and correlation IDs."""
    for endpoint in ("/health", "/api/v1/health"):
        resp = client.get(endpoint)
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "success"
        assert data["data"]["status"] == "ok"
        assert data["data"]["database_status"] == "connected"
        assert "X-Request-ID" in resp.headers
        assert "X-Process-Time" in resp.headers


def test_session_lifecycle_and_pagination(client: TestClient) -> None:
    """Verify creating, listing with pagination, retrieving, updating, and closing sessions."""
    # 1. Create a new session
    create_payload = {
        "title": "Advanced Multimodal Computing",
        "session_type": "interactive_seminar",
        "settings": {"audio_threshold": 0.02},
    }
    create_resp = client.post("/api/v1/sessions", json=create_payload)
    assert create_resp.status_code == 201
    created_data = create_resp.json()["data"]
    session_id = created_data["session_id"]
    assert created_data["title"] == "Advanced Multimodal Computing"
    assert created_data["status"] == "active"
    assert created_data["session_type"] == "interactive_seminar"

    # 2. List sessions with pagination
    list_resp = client.get("/api/v1/sessions?limit=5&offset=0")
    assert list_resp.status_code == 200
    page_data = list_resp.json()["data"]
    assert page_data["total"] >= 2  # Demo session + newly created session
    assert len(page_data["items"]) >= 2
    assert page_data["items"][0]["session_id"] == session_id

    # 3. Retrieve single session
    get_resp = client.get(f"/api/v1/sessions/{session_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["data"]["id"] == session_id

    # 4. Patch status to paused
    patch_resp = client.patch(f"/api/v1/sessions/{session_id}/status", json={"status": "paused", "duration_seconds": 120.0})
    assert patch_resp.status_code == 200
    assert patch_resp.json()["data"]["status"] == "paused"
    assert patch_resp.json()["data"]["duration_seconds"] == 120.0

    # 5. Safe session closure
    close_resp = client.post(f"/api/v1/sessions/{session_id}/close", json={"notes": "Completed seminar lecture"})
    assert close_resp.status_code == 200
    assert close_resp.json()["data"]["status"] == "completed"


def test_attendance_and_roster_mapping(client: TestClient) -> None:
    """Verify participant attendance query and manual roster mapping."""
    # Get existing demo session
    sessions_resp = client.get("/api/v1/sessions?limit=1")
    demo_session_id = sessions_resp.json()["data"]["items"][0]["session_id"]

    # 1. Retrieve attendance summary
    att_resp = client.get(f"/api/v1/sessions/{demo_session_id}/attendance")
    assert att_resp.status_code == 200
    att_data = att_resp.json()["data"]
    assert att_data["session_id"] == demo_session_id
    assert att_data["total_participants"] >= 1
    assert "present_count" in att_data

    # 2. Map a new roster entry
    roster_payload = {
        "track_id": 99,
        "roster_name": "New Enrolled Student",
        "student_id": "STU-9900",
        "notes": "Added late to section",
    }
    roster_resp = client.post(f"/api/v1/sessions/{demo_session_id}/roster", json=roster_payload)
    assert roster_resp.status_code == 201
    assert roster_resp.json()["data"]["roster_name"] == "New Enrolled Student"


def test_session_analytics_and_comparison(client: TestClient) -> None:
    """Verify session summary analytics and cross-session comparison with guardrails."""
    # Create two sessions with different types
    s1 = client.post("/api/v1/sessions", json={"title": "Lecture CS", "session_type": "lecture"}).json()["data"]["session_id"]
    s2 = client.post("/api/v1/sessions", json={"title": "Exam CS", "session_type": "quiet_study_or_exam"}).json()["data"]["session_id"]

    # 1. Session Analytics
    analytics_resp = client.get(f"/api/v1/sessions/{s1}/analytics")
    assert analytics_resp.status_code == 200
    analytics_data = analytics_resp.json()["data"]
    assert analytics_data["session_id"] == s1
    assert "visual_observation_coverage_percentage" in analytics_data
    assert "technical_quality" in analytics_data

    # 2. Compare Sessions (Incompatible warning expected)
    comp_resp = client.get(f"/api/v1/analytics/compare?session_a_id={s1}&session_b_id={s2}")
    assert comp_resp.status_code == 200
    comp_data = comp_resp.json()["data"]
    assert comp_data["is_compatible"] is False
    assert "Incompatible session types" in comp_data["compatibility_warning"]

    # 3. Longitudinal Trends
    long_resp = client.get("/api/v1/analytics/longitudinal")
    assert long_resp.status_code == 200
    assert "weekly_summaries" in long_resp.json()["data"]


def test_report_downloads(client: TestClient) -> None:
    """Verify downloading HTML, structured JSON, and multi-section CSV reports."""
    sessions_resp = client.get("/api/v1/sessions?limit=1")
    demo_session_id = sessions_resp.json()["data"]["items"][0]["session_id"]

    # 1. HTML Report
    html_resp = client.get(f"/api/v1/sessions/{demo_session_id}/reports/html")
    assert html_resp.status_code == 200
    assert "text/html" in html_resp.headers["Content-Type"]
    assert "<!DOCTYPE html>" in html_resp.text
    assert "OBSERVOX Classroom Observation Report" in html_resp.text

    # 2. JSON Export
    json_resp = client.get(f"/api/v1/sessions/{demo_session_id}/reports/json")
    assert json_resp.status_code == 200
    assert "application/json" in json_resp.headers["Content-Type"]
    assert "attachment;" in json_resp.headers["Content-Disposition"]

    # 3. CSV Export
    csv_resp = client.get(f"/api/v1/sessions/{demo_session_id}/reports/csv")
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["Content-Type"]
    assert "=== OBSERVOX COMPLETE CLASSROOM OBSERVATION REPORT ===" in csv_resp.text


def test_recommendations_and_feedback(client: TestClient) -> None:
    """Verify recommendation querying and recording instructor feedback."""
    sessions_resp = client.get("/api/v1/sessions?limit=1")
    demo_session_id = sessions_resp.json()["data"]["items"][0]["session_id"]

    # 1. List recommendations
    recs_resp = client.get(f"/api/v1/sessions/{demo_session_id}/recommendations")
    assert recs_resp.status_code == 200
    recs = recs_resp.json()["data"]
    assert len(recs) >= 1
    rec_id = recs[0]["id"]

    # 2. Submit instructor feedback
    feedback_payload = {
        "action": "accept",
        "rating": 5,
        "comment": "Changed lecture pace following the prompt",
        "rule_name": recs[0]["rule_source"],
    }
    fb_resp = client.post(f"/api/v1/recommendations/{rec_id}/feedback?session_id={demo_session_id}", json=feedback_payload)
    assert fb_resp.status_code == 201
    assert fb_resp.json()["data"]["action"] == "accept"
    assert fb_resp.json()["data"]["rating"] == 5

    # 3. Check feedback stats
    stats_resp = client.get("/api/v1/feedback/stats")
    assert stats_resp.status_code == 200
    assert stats_resp.json()["data"]["accepted_count"] >= 1


def test_auth_registration_login_and_profile(client: TestClient) -> None:
    """Verify PBKDF2 password registration, login token generation, and profile endpoint."""
    # 1. Register new user
    reg_payload = {
        "username": "dr_alice",
        "email": "alice@university.edu",
        "password": "SecurePassword123!",
        "full_name": "Dr. Alice Smith",
        "role": "instructor",
    }
    reg_resp = client.post("/api/v1/auth/register", json=reg_payload)
    assert reg_resp.status_code == 201
    assert reg_resp.json()["data"]["username"] == "dr_alice"

    # Duplicate username should return 409 Conflict
    dup_resp = client.post("/api/v1/auth/register", json=reg_payload)
    assert dup_resp.status_code == 409

    # 2. Login
    login_resp = client.post("/api/v1/auth/login", json={"username": "dr_alice", "password": "SecurePassword123!"})
    assert login_resp.status_code == 200
    token_data = login_resp.json()["data"]
    access_token = token_data["access_token"]
    assert token_data["token_type"] == "bearer"

    # Bad password should return 401
    bad_login = client.post("/api/v1/auth/login", json={"username": "dr_alice", "password": "WrongPassword"})
    assert bad_login.status_code == 401

    # 3. Profile /me with Bearer token
    me_resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access_token}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["data"]["username"] == "dr_alice"
    assert me_resp.json()["data"]["role"] == "instructor"


def test_api_error_handling_and_correlation_headers(client: TestClient) -> None:
    """Verify 404 for missing resources, 422 for malformed payloads, and correlation IDs."""
    # 1. 404 on missing session
    resp_404 = client.get("/api/v1/sessions/non_existent_session_id")
    assert resp_404.status_code == 404
    assert resp_404.json()["status"] == "error"
    assert "not found" in resp_404.json()["error"].lower()
    assert "X-Request-ID" in resp_404.headers

    # 2. 422 on invalid create session payload (empty title)
    resp_422 = client.post("/api/v1/sessions", json={"title": ""})
    assert resp_422.status_code == 422
    assert resp_422.json()["status"] == "error"

    # 3. Custom client correlation ID preserved
    custom_corr_id = "test-corr-id-12345"
    resp_corr = client.get("/health", headers={"X-Request-ID": custom_corr_id})
    assert resp_corr.headers["X-Request-ID"] == custom_corr_id
    assert resp_corr.json()["correlation_id"] == custom_corr_id

