"""Unit tests for privacy controls and bounded chunked upload validation."""

from __future__ import annotations

import io
from pathlib import Path
import pytest

from observox.config.settings import AppConfig, get_config
from observox.core.exceptions import ValidationError
from observox.privacy.controls import (
    assert_demo_mode_hardware_isolation,
    enforce_sensor_consent,
    get_privacy_posture_summary,
    validate_no_biometric_schema,
)
from observox.utils.security import save_uploaded_file_chunked


class _NamedBuffer(io.BytesIO):
    def __init__(self, data: bytes, name: str) -> None:
        super().__init__(data)
        self.name = name
        self.size = len(data)


def test_enforce_sensor_consent_blocks_unconfirmed_live_capture() -> None:
    cfg = get_config(force_reload=True)
    with pytest.raises(ValidationError):
        enforce_sensor_consent(confirmed=False, config=cfg, mode="webcam")

    rec = enforce_sensor_consent(confirmed=True, config=cfg, mode="webcam")
    assert rec.confirmed is True
    assert rec.mode == "webcam"

    demo_rec = enforce_sensor_consent(confirmed=False, config=cfg, mode="synthetic_demo")
    assert demo_rec.mode == "synthetic_demo"


def test_assert_demo_mode_hardware_isolation_blocks_when_demo_mode_enabled() -> None:
    cfg = AppConfig(demo_mode=True)
    with pytest.raises(ValidationError):
        assert_demo_mode_hardware_isolation(cfg)

    local_cfg = AppConfig(demo_mode=False)
    assert_demo_mode_hardware_isolation(local_cfg)


def test_validate_no_biometric_schema_rejects_prohibited_columns() -> None:
    assert validate_no_biometric_schema(["id", "session_id", "track_id", "bbox_x"]) is True

    with pytest.raises(ValueError, match="Prohibited biometric"):
        validate_no_biometric_schema(["id", "face_embedding", "emotion_label"])


def test_get_privacy_posture_summary_reports_zero_biometrics() -> None:
    posture = get_privacy_posture_summary()
    assert posture["biometric_embeddings_stored"] is False
    assert posture["voiceprints_stored"] is False
    assert posture["emotion_or_cognitive_scoring"] is False
    assert posture["teacher_manual_confirmation_required"] is True


def test_save_uploaded_file_chunked_success_and_rejections(tmp_path: Path) -> None:
    # Valid WAV header
    wav_payload = b"RIFF\x24\x00\x00\x00WAVEfmt " + (b"\x00" * 32)
    out_wav = tmp_path / "valid.wav"
    written = save_uploaded_file_chunked(
        _NamedBuffer(wav_payload, "valid.wav"),
        out_wav,
        ".wav",
        max_bytes=1024,
        chunk_size=16,
    )
    assert written == len(wav_payload)
    assert out_wav.exists()

    # Empty upload rejected and unlinked
    out_empty = tmp_path / "empty.wav"
    with pytest.raises(ValidationError):
        save_uploaded_file_chunked(_NamedBuffer(b"", "empty.wav"), out_empty, ".wav", max_bytes=1024)
    assert not out_empty.exists()

    # Bad magic bytes rejected and unlinked
    out_bad = tmp_path / "bad.wav"
    with pytest.raises(ValidationError):
        save_uploaded_file_chunked(
            _NamedBuffer(b"MZ_FAKE_EXECUTABLE_BYTES", "bad.wav"),
            out_bad,
            ".wav",
            max_bytes=1024,
        )
    assert not out_bad.exists()

    # Oversized stream exceeding max_bytes rejected cleanly even without declared size
    class _UnboundedStream(io.BytesIO):
        pass

    out_big = tmp_path / "big.wav"
    oversized = b"RIFF\x24\x00\x00\x00WAVE" + (b"A" * 200)
    with pytest.raises(ValidationError):
        save_uploaded_file_chunked(_UnboundedStream(oversized), out_big, ".wav", max_bytes=64, chunk_size=32)
    assert not out_big.exists()
