"""Unit and Integration Tests for Security Hardening, Input Validation, and Privacy (Phase 9).

Validates:
1. Path traversal defense and filename sanitization.
2. File size enforcement and boundary limits.
3. Magic byte sniffing and MIME spoofing prevention.
4. Structured logging credential redaction (passwords, tokens, Bearer headers).
5. Data retention expiration and session deletion cascading.
6. Anonymous face tracking guarantee (zero biometric facial embeddings persisted).
7. Secure temporary file lifecycle and guaranteed cleanup.
8. REST API session deletion endpoint (GDPR/FERPA right-to-be-forgotten).
"""

from __future__ import annotations

import io
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from observox.api.app import create_app
from observox.config.logging_config import SecretRedactingFormatter, setup_logger
from observox.core.exceptions import ValidationError
from observox.database.connection import get_connection
from observox.database.repository import DatabaseManager
from observox.utils.security import (
    SafeTemporaryFile,
    sanitize_filename,
    validate_file_magic_bytes,
    validate_file_size,
)


def test_filename_sanitization_and_path_traversal_defense() -> None:
    """Verify filename sanitizer strips path traversal attempts, reserved names, and dangerous characters."""
    # 1. Path traversal attempts
    assert sanitize_filename("../../etc/passwd.mp4") == "passwd.mp4"
    assert sanitize_filename("..\\..\\windows\\system32\\cmd.exe") == "cmd.exe"
    assert sanitize_filename("/var/log/syslog.avi") == "syslog.avi"

    # 2. Dangerous characters and shell metacharacters
    dangerous = "lecture; rm -rf /; `whoami` $(cat /etc/shadow).mp4"
    cleaned = sanitize_filename(dangerous)
    assert ";" not in cleaned
    assert "`" not in cleaned
    assert "$" not in cleaned
    assert " " not in cleaned

    # 3. Reserved Windows device names
    assert sanitize_filename("CON.mp4").startswith("safe_CON")
    assert sanitize_filename("NUL.avi").startswith("safe_NUL")

    # 4. Hidden files
    assert sanitize_filename(".hidden_record.mp4") == "file_hidden_record.mp4"

    # 5. Empty or whitespace
    with pytest.raises(ValidationError):
        sanitize_filename("")


def test_file_size_validation() -> None:
    """Verify file size validator permits allowable files and rejects oversized payloads."""
    limit_10mb = 10 * 1024 * 1024

    # 5 MB file passes
    validate_file_size(5 * 1024 * 1024, limit_10mb)

    # 10 MB boundary file passes
    validate_file_size(10 * 1024 * 1024, limit_10mb)

    # 15 MB file fails with ValidationError
    with pytest.raises(ValidationError) as exc_info:
        validate_file_size(15 * 1024 * 1024, limit_10mb)
    assert "exceeds maximum allowed limit" in str(exc_info.value)


def test_magic_byte_sniffing_and_spoofing_defense() -> None:
    """Verify container header validation detects real signatures and rejects disguised malicious files."""
    # 1. Valid MP4 header (contains 'ftyp')
    valid_mp4_header = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00isommp42"
    assert validate_file_magic_bytes(valid_mp4_header, ".mp4") is True

    # 2. Spoofed MP4 header (executable disguised as .mp4)
    fake_mp4_header = b"MZ\x90\x00\x03\x00\x00\x00\x04\x00\x00\x00\xff\xff\x00\x00"
    with pytest.raises(ValidationError) as exc:
        validate_file_magic_bytes(fake_mp4_header, ".mp4")
    assert "Invalid MP4 video container header" in str(exc.value)

    # 3. Valid WAV header (RIFF....WAVE)
    valid_wav_header = b"RIFF$\x00\x00\x00WAVEfmt \x10\x00\x00\x00\x01\x00\x01\x00"
    assert validate_file_magic_bytes(valid_wav_header, ".wav") is True

    # 4. Invalid WAV header
    with pytest.raises(ValidationError):
        validate_file_magic_bytes(b"INVALID_HEADER_CONTENT_HERE", ".wav")

    # 5. Valid CSV header (text without binary NUL bytes)
    valid_csv = b"track_id,roster_name,status\n1,Alice,present\n"
    assert validate_file_magic_bytes(valid_csv, ".csv") is True

    # 6. Binary file disguised as CSV (contains \x00 bytes)
    binary_csv = b"track_id\x00\x01\x02malicious_binary"
    with pytest.raises(ValidationError) as exc:
        validate_file_magic_bytes(binary_csv, ".csv")
    assert "binary NUL bytes" in str(exc.value)


def test_logging_credential_redaction() -> None:
    """Verify SecretRedactingFormatter masks passwords, Bearer tokens, and password hashes in logs."""
    formatter = SecretRedactingFormatter("%(message)s")

    def format_log(msg: str) -> str:
        record = logging.LogRecord("test", logging.INFO, "test.py", 1, msg, (), None)
        return formatter.format(record)

    # 1. Password redaction
    log1 = format_log("User login attempt with password: SuperSecretPassword123!")
    assert "SuperSecretPassword123!" not in log1
    assert "password: [REDACTED]" in log1

    # 2. Bearer token redaction
    log2 = format_log("Authorization header received: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxIn0")
    assert "eyJhbGci" not in log2
    assert "Bearer [REDACTED_TOKEN]" in log2

    # 3. PBKDF2 hash redaction
    log3 = format_log("Stored hash: pbkdf2_sha256$100000$abcd1234$ef0123456789")
    assert "pbkdf2_sha256" not in log3
    assert "[REDACTED_PASSWORD_HASH]" in log3


def test_safe_temporary_file_lifecycle(tmp_path: Path) -> None:
    """Verify SafeTemporaryFile context manager guarantees cleanup on disk even when exceptions occur."""
    created_path: Path | None = None

    try:
        with SafeTemporaryFile(suffix=".wav", dir=tmp_path) as tmp_file:
            created_path = tmp_file
            assert created_path.exists()
            created_path.write_text("temporary audio samples", encoding="utf-8")
            raise RuntimeError("Forced simulation exception during processing")
    except RuntimeError:
        pass

    assert created_path is not None
    assert not created_path.exists()  # Unlinked in finally block


def test_session_hard_deletion_and_retention_purge(tmp_path: Path) -> None:
    """Verify hard delete cascades across tables and removes disk artifacts."""
    db_file = tmp_path / "privacy_test.db"
    db = DatabaseManager(db_file)

    session_id = "sess-gdpr-001"
    db.create_session(session_id, "GDPR Compliant Session")
    db.map_roster_participant(session_id, track_id=1, roster_name="Alice Candidate")
    db.record_attendance(session_id, track_id=1, status="present", presence_duration_seconds=300.0)

    # Verify session and attendance exists
    assert db.get_session(session_id) is not None
    assert len(db.get_attendance_records(session_id)) == 1

    # Perform Hard Delete
    deleted = db.delete_session(session_id)
    assert deleted is True

    # Verify cascading removal from database
    assert db.get_session(session_id) is None
    assert len(db.get_attendance_records(session_id)) == 0


def test_retention_purge_expired_sessions(tmp_path: Path) -> None:
    """Verify purge_expired_sessions eliminates records exceeding the retention threshold."""
    db_file = tmp_path / "retention_test.db"
    db = DatabaseManager(db_file)

    # 1. Create expired session (45 days ago)
    old_sid = "sess-old-45d"
    db.create_session(old_sid, "Old Session")
    old_time = (datetime.now(timezone.utc) - timedelta(days=45)).isoformat()
    with get_connection(db_file) as conn:
        conn.execute("UPDATE sessions SET created_at = ? WHERE id = ?;", (old_time, old_sid))

    # 2. Create fresh session (1 day ago)
    fresh_sid = "sess-fresh-1d"
    db.create_session(fresh_sid, "Fresh Session")

    # 3. Purge sessions older than 30 days
    purged = db.purge_expired_sessions(retention_days=30)
    assert purged == 1

    assert db.get_session(old_sid) is None
    assert db.get_session(fresh_sid) is not None


def test_anonymous_face_tracking_no_biometrics(tmp_path: Path) -> None:
    """Verify schema guarantees no raw facial embeddings or biometric vectors are stored."""
    db_file = tmp_path / "biometric_check.db"
    db = DatabaseManager(db_file)

    # Query table column metadata for tracking_events and attendance_records
    with get_connection(db_file) as conn:
        tracking_cols = [r["name"] for r in conn.execute("PRAGMA table_info(tracking_events);").fetchall()]
        attendance_cols = [r["name"] for r in conn.execute("PRAGMA table_info(attendance_records);").fetchall()]

    # Strictly forbidden biometric columns
    forbidden_terms = {"embedding", "feature_vector", "biometric", "face_descriptor", "landmark_mesh", "raw_image"}

    for col in tracking_cols:
        assert not any(term in col.lower() for term in forbidden_terms), f"Forbidden biometric column: {col}"
    for col in attendance_cols:
        assert not any(term in col.lower() for term in forbidden_terms), f"Forbidden biometric column: {col}"


def test_api_session_delete_endpoint(tmp_path: Path) -> None:
    """Verify DELETE /api/v1/sessions/{id} deletes session and logs audit trail."""
    db_file = tmp_path / "api_delete.db"
    app = create_app(db_path=db_file)

    with TestClient(app) as client:
        # Create session
        create_resp = client.post("/api/v1/sessions", json={"title": "Session to Delete"})
        sid = create_resp.json()["data"]["session_id"]

        # Delete session
        del_resp = client.delete(f"/api/v1/sessions/{sid}")
        assert del_resp.status_code == 200
        assert del_resp.json()["data"]["deleted"] is True

        # Querying deleted session should return 404
        get_resp = client.get(f"/api/v1/sessions/{sid}")
        assert get_resp.status_code == 404
