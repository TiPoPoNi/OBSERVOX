"""Privacy controls, consent enforcement, biometric isolation verification, and demo separation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List

from observox.config.settings import AppConfig, get_config
from observox.core.exceptions import ValidationError


PROHIBITED_BIOMETRIC_COLUMNS = {
    "face_embedding",
    "embedding",
    "biometric_vector",
    "voiceprint",
    "speaker_embedding",
    "emotion_label",
    "attention_score",
}


@dataclass(frozen=True)
class ConsentRecord:
    """Represents explicit classroom participant consent verification for local capture."""

    confirmed: bool
    actor: str
    mode: str  # "webcam" | "video_upload" | "microphone" | "synthetic_demo"
    timestamp_utc: str
    note: str = ""


def enforce_sensor_consent(
    confirmed: bool, config: AppConfig | None = None, mode: str = "live"
) -> ConsentRecord:
    """Enforce explicit notification/consent before accessing physical classroom media."""
    cfg = config or get_config()
    if mode != "synthetic_demo" and cfg.privacy.require_explicit_consent and not confirmed:
        raise ValidationError(
            "Explicit participant notification and privacy consent confirmation is required before capturing or processing classroom media."
        )
    return ConsentRecord(
        confirmed=bool(confirmed),
        actor="instructor",
        mode=mode,
        timestamp_utc=datetime.now(timezone.utc).isoformat(),
    )


def assert_demo_mode_hardware_isolation(config: AppConfig | None = None) -> None:
    """Prevent hardware capture when running in sandboxed Public Portfolio Demo Mode."""
    cfg = config or get_config()
    if cfg.demo_mode:
        raise ValidationError(
            "Physical camera and microphone capture is disabled in Public Demo Mode (OBSERVOX_DEMO_MODE=true). "
            "Use the Synthetic Classroom Simulation or run OBSERVOX locally for hardware capture."
        )


def validate_no_biometric_schema(column_names: List[str]) -> bool:
    """Verify database or export table columns contain no biometric or psychological columns."""
    lowered = {c.lower() for c in column_names}
    violations = lowered & PROHIBITED_BIOMETRIC_COLUMNS
    if violations:
        raise ValueError(f"Prohibited biometric/psychological columns detected: {sorted(violations)}")
    return True


def get_privacy_posture_summary(config: AppConfig | None = None) -> Dict[str, Any]:
    """Return structured privacy safeguards metadata for the Privacy Center UI and diagnostics."""
    cfg = config or get_config()
    return {
        "local_first_execution": True,
        "demo_mode_active": cfg.demo_mode,
        "require_explicit_consent": cfg.privacy.require_explicit_consent,
        "delete_raw_media_after_processing": cfg.privacy.delete_raw_media_after_processing,
        "data_retention_days": cfg.privacy.data_retention_days,
        "biometric_embeddings_stored": False,
        "voiceprints_stored": False,
        "emotion_or_cognitive_scoring": False,
        "raw_frames_persisted": False,
        "teacher_manual_confirmation_required": True,
        "appropriate_use_notice": (
            "OBSERVOX provides observable classroom activity indicators and attendance assistance only. "
            "Deployments involving minors or K-12 institutions must obtain institutional IRB/guardian consent "
            "and comply with applicable institutional policies; this software does not constitute a formal legal certification."
        ),
    }
