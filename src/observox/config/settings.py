"""Centralized application configuration settings.

Handles typed settings, directory resolution, environment variable defaults
(supporting both primary variables and OBSERVOX_* container aliases), validation,
and runtime configuration overrides for all subsystems.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv

# Resolve project root relative to configuration module
PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent.parent.parent

# Load local .env file if available
load_dotenv(PROJECT_ROOT / ".env")

APP_VERSION = "2.0.0"


def _getenv(primary: str, *aliases: str, default: str = "") -> str:
    """Resolve an environment variable supporting aliases cleanly."""
    for key in (primary, *aliases):
        val = os.getenv(key)
        if val is not None and val != "":
            return val
    return default


@dataclass(frozen=True)
class StorageConfig:
    """Storage and filesystem path settings."""

    root_dir: Path = PROJECT_ROOT
    data_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "data")
    models_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "data" / "models")
    ml_models_dir: Path = field(
        default_factory=lambda: Path(_getenv("ML_MODELS_DIR", "OBSERVOX_MODELS_DIR", default=str(PROJECT_ROOT / "models")))
    )
    experiments_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "experiments")
    registry_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "model_registry")
    sessions_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "data" / "sessions")
    samples_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "data" / "samples")
    exports_dir: Path = field(
        default_factory=lambda: Path(_getenv("EXPORTS_DIR", "OBSERVOX_EXPORTS_DIR", default=str(PROJECT_ROOT / "exports")))
    )
    log_dir: Path = field(
        default_factory=lambda: Path(_getenv("LOG_DIR", "OBSERVOX_LOG_DIR", default=str(PROJECT_ROOT / "logs")))
    )
    database_path: Path = field(
        default_factory=lambda: Path(
            _getenv("DATABASE_PATH", "OBSERVOX_DATABASE_PATH", default=str(PROJECT_ROOT / "data" / "sessions" / "attendance.db"))
        )
    )

    @staticmethod
    def _resolve_default_model_path() -> Path:
        """Resolve the local MediaPipe face detection model path."""
        env_path = _getenv("MODEL_PATH", "MEDIAPIPE_MODEL_PATH", default="")
        if env_path:
            return Path(env_path)
        default_task = PROJECT_ROOT / "data" / "models" / "blaze_face_short_range.task"
        if default_task.exists():
            return default_task
        default_tflite = PROJECT_ROOT / "data" / "models" / "blaze_face_short_range.tflite"
        if default_tflite.exists():
            return default_tflite
        return default_task

    face_model_path: Path = field(
        default_factory=lambda: StorageConfig._resolve_default_model_path()
    )


@dataclass(frozen=True)
class VisionConfig:
    """Computer vision, face detection, and tracking parameters."""

    camera_index: int = int(_getenv("CAMERA_INDEX", default="0"))
    frame_width: int = int(_getenv("FRAME_WIDTH", default="640"))
    frame_height: int = int(_getenv("FRAME_HEIGHT", default="480"))
    target_fps: int = int(_getenv("TARGET_FPS", default="15"))
    min_detection_confidence: float = float(_getenv("DETECTION_CONFIDENCE_THRESHOLD", default="0.5"))
    track_iou_threshold: float = float(_getenv("TRACK_IOU_THRESHOLD", default="0.3"))
    track_max_inactive_frames: int = int(_getenv("TRACK_MAX_INACTIVE_FRAMES", default="15"))
    max_disappearance_seconds: float = float(_getenv("VISION_MAX_DISAPPEARANCE_SECONDS", default="2.0"))


@dataclass(frozen=True)
class AudioConfig:
    """Audio capture, VAD, and acoustic signal processing parameters."""

    sample_rate: int = int(_getenv("AUDIO_SAMPLE_RATE", default="16000"))
    window_duration_seconds: float = float(_getenv("AUDIO_WINDOW_SECONDS", default="5.0"))
    rms_activity_threshold: float = float(_getenv("AUDIO_RMS_THRESHOLD", default="0.015"))
    zcr_activity_threshold: float = float(_getenv("AUDIO_ZCR_THRESHOLD", default="0.05"))
    silence_threshold: float = float(_getenv("AUDIO_SILENCE_THRESHOLD", default="0.005"))
    high_noise_threshold: float = float(_getenv("AUDIO_HIGH_NOISE_THRESHOLD", default="0.12"))


@dataclass(frozen=True)
class AttendanceConfig:
    """Presence-based attendance rules and thresholds."""

    min_presence_percentage: float = float(_getenv("MIN_PRESENCE_PERCENTAGE", default="75.0"))
    min_presence_duration_seconds: float = float(_getenv("MIN_PRESENCE_DURATION_SECONDS", default="300.0"))
    max_disappearance_seconds: float = float(_getenv("MAX_DISAPPEARANCE_SECONDS", default="30.0"))
    min_detection_quantum_seconds: float = float(_getenv("MIN_DETECTION_QUANTUM_SECONDS", default="1.0"))
    borderline_tolerance_percentage: float = float(_getenv("BORDERLINE_TOLERANCE_PERCENTAGE", default="10.0"))


@dataclass(frozen=True)
class FusionConfig:
    """Multimodal fusion scoring weights and confidence parameters."""

    window_duration_seconds: float = float(_getenv("FUSION_WINDOW_SECONDS", default="5.0"))
    weight_visual_presence: float = float(_getenv("WEIGHT_VISUAL_PRESENCE", default="0.4"))
    weight_audio_activity: float = float(_getenv("WEIGHT_AUDIO_ACTIVITY", default="0.4"))
    weight_movement: float = float(_getenv("WEIGHT_MOVEMENT", default="0.2"))
    low_activity_threshold: float = float(_getenv("LOW_ACTIVITY_THRESHOLD", default="30.0"))
    high_activity_threshold: float = float(_getenv("HIGH_ACTIVITY_THRESHOLD", default="70.0"))
    min_confidence_threshold: float = float(_getenv("MIN_CONFIDENCE_THRESHOLD", default="0.30"))


@dataclass(frozen=True)
class AgentConfig:
    """Pedagogical recommendation rule thresholds and cooldown settings."""

    sustained_low_threshold: float = float(_getenv("AGENT_LOW_ACTIVITY_THRESHOLD", default="30.0"))
    sustained_low_windows: int = int(_getenv("AGENT_LOW_ACTIVITY_WINDOWS", default="3"))
    high_noise_threshold: float = float(_getenv("AGENT_HIGH_NOISE_THRESHOLD", default="0.08"))
    high_interaction_audio: float = float(_getenv("AGENT_HIGH_AUDIO_THRESHOLD", default="60.0"))
    high_interaction_movement: float = float(_getenv("AGENT_HIGH_MOVEMENT_THRESHOLD", default="40.0"))
    reduced_visual_threshold: float = float(_getenv("AGENT_REDUCED_VISUAL_THRESHOLD", default="50.0"))
    prolonged_silence_windows: int = int(_getenv("AGENT_SILENCE_WINDOWS", default="4"))
    cooldown_seconds: float = float(_getenv("AGENT_COOLDOWN_SECONDS", default="30.0"))


@dataclass(frozen=True)
class ApiConfig:
    """Backend REST API server settings."""

    host: str = _getenv("API_HOST", default="127.0.0.1")
    port: int = int(_getenv("API_PORT", default="8000"))
    reload: bool = _getenv("API_RELOAD", default="false").lower() == "true"
    api_prefix: str = "/api/v1"
    rate_limit_per_minute: int = int(_getenv("API_RATE_LIMIT", default="120"))


@dataclass(frozen=True)
class AuthConfig:
    """Authentication and session security settings."""

    enabled: bool = _getenv("AUTH_ENABLED", default="false").lower() == "true"
    secret_key: str = _getenv("AUTH_SECRET_KEY", "SECRET_KEY", default="observox-development-secret-key-32b-min")
    token_expire_minutes: int = int(_getenv("AUTH_TOKEN_EXPIRE_MINUTES", default="1440"))
    algorithm: str = "HS256"


@dataclass(frozen=True)
class SecurityConfig:
    """Application and input security settings."""

    max_upload_size_mb: int = int(_getenv("MAX_UPLOAD_SIZE_MB", default="500"))
    max_audio_upload_size_mb: int = int(_getenv("MAX_AUDIO_UPLOAD_SIZE_MB", default="100"))
    max_csv_upload_size_mb: int = int(_getenv("MAX_CSV_UPLOAD_SIZE_MB", default="10"))
    allowed_video_extensions: tuple = (".mp4", ".avi", ".mov")
    allowed_audio_extensions: tuple = (".wav", ".mp3", ".flac", ".ogg")
    allowed_csv_extensions: tuple = (".csv",)
    redact_logs: bool = _getenv("REDACT_LOGS", default="true").lower() == "true"


@dataclass(frozen=True)
class PrivacyConfig:
    """Classroom privacy, biometric isolation, and retention controls."""

    require_explicit_consent: bool = _getenv("REQUIRE_EXPLICIT_CONSENT", default="true").lower() == "true"
    data_retention_days: int = int(_getenv("DATA_RETENTION_DAYS", default="30"))
    delete_raw_media_after_processing: bool = (
        _getenv("DELETE_RAW_MEDIA_AFTER_PROCESSING", default="true").lower() == "true"
    )
    anonymous_tracking_only: bool = True
    cloud_media_offloading: bool = False


@dataclass(frozen=True)
class AppConfig:
    """Top-level application settings container."""

    version: str = APP_VERSION
    env: str = _getenv("APP_ENV", "OBSERVOX_ENV", default="development")
    log_level: str = _getenv("LOG_LEVEL", "OBSERVOX_LOG_LEVEL", default="INFO")
    demo_mode: bool = _getenv("OBSERVOX_DEMO_MODE", "DEMO_MODE", default="false").lower() == "true"
    anomaly_strategy: str = _getenv("ANOMALY_STRATEGY", default="isolation_forest")
    storage: StorageConfig = field(default_factory=StorageConfig)
    vision: VisionConfig = field(default_factory=VisionConfig)
    audio: AudioConfig = field(default_factory=AudioConfig)
    attendance: AttendanceConfig = field(default_factory=AttendanceConfig)
    fusion: FusionConfig = field(default_factory=FusionConfig)
    agent: AgentConfig = field(default_factory=AgentConfig)
    api: ApiConfig = field(default_factory=ApiConfig)
    auth: AuthConfig = field(default_factory=AuthConfig)
    security: SecurityConfig = field(default_factory=SecurityConfig)
    privacy: PrivacyConfig = field(default_factory=PrivacyConfig)

    def ensure_directories(self) -> None:
        """Create required runtime data directories if they do not exist."""
        self.storage.data_dir.mkdir(parents=True, exist_ok=True)
        self.storage.models_dir.mkdir(parents=True, exist_ok=True)
        self.storage.sessions_dir.mkdir(parents=True, exist_ok=True)
        self.storage.samples_dir.mkdir(parents=True, exist_ok=True)
        self.storage.log_dir.mkdir(parents=True, exist_ok=True)
        self.storage.database_path.parent.mkdir(parents=True, exist_ok=True)

    def validate(self) -> List[str]:
        """Validate configuration parameters and return human-readable error strings."""
        errors: List[str] = []
        total_w = (
            self.fusion.weight_visual_presence
            + self.fusion.weight_audio_activity
            + self.fusion.weight_movement
        )
        if total_w <= 0.0:
            errors.append("Multimodal fusion weights must sum to a positive value (> 0.0).")
        if not (0.0 <= self.vision.min_detection_confidence <= 1.0):
            errors.append("Vision detection confidence must be between 0.0 and 1.0.")
        if not (0.0 <= self.vision.track_iou_threshold <= 1.0):
            errors.append("Tracking IoU threshold must be between 0.0 and 1.0.")
        if not (0.0 <= self.attendance.min_presence_percentage <= 100.0):
            errors.append("Minimum presence percentage must be between 0.0 and 100.0.")
        if self.privacy.data_retention_days < 1:
            errors.append("Data retention period must be at least 1 day.")
        if self.audio.window_duration_seconds <= 0.0:
            errors.append("Audio analysis window duration must be > 0 seconds.")
        return errors

    def with_overrides(
        self,
        overrides: Optional[Dict[str, Any]] = None,
        *,
        vision_overrides: Optional[Dict[str, Any]] = None,
        audio_overrides: Optional[Dict[str, Any]] = None,
        attendance_overrides: Optional[Dict[str, Any]] = None,
        fusion_overrides: Optional[Dict[str, Any]] = None,
        agent_overrides: Optional[Dict[str, Any]] = None,
        api_overrides: Optional[Dict[str, Any]] = None,
        auth_overrides: Optional[Dict[str, Any]] = None,
        security_overrides: Optional[Dict[str, Any]] = None,
        privacy_overrides: Optional[Dict[str, Any]] = None,
        top_level_overrides: Optional[Dict[str, Any]] = None,
    ) -> "AppConfig":
        """Return a new AppConfig instance with dynamic runtime overrides applied."""
        raw_overrides = overrides or {}
        v_ov = vision_overrides or raw_overrides.get("vision", {})
        a_ov = audio_overrides or raw_overrides.get("audio", {})
        att_ov = attendance_overrides or raw_overrides.get("attendance", {})
        f_ov = fusion_overrides or raw_overrides.get("fusion", {})
        ag_ov = agent_overrides or raw_overrides.get("agent", {})
        api_ov = api_overrides or raw_overrides.get("api", {})
        auth_ov = auth_overrides or raw_overrides.get("auth", {})
        sec_ov = security_overrides or raw_overrides.get("security", {})
        priv_ov = privacy_overrides or raw_overrides.get("privacy", {})
        top_ov = top_level_overrides or {}

        return replace(
            self,
            vision=replace(self.vision, **v_ov) if v_ov else self.vision,
            audio=replace(self.audio, **a_ov) if a_ov else self.audio,
            attendance=replace(self.attendance, **att_ov) if att_ov else self.attendance,
            fusion=replace(self.fusion, **f_ov) if f_ov else self.fusion,
            agent=replace(self.agent, **ag_ov) if ag_ov else self.agent,
            api=replace(self.api, **api_ov) if api_ov else self.api,
            auth=replace(self.auth, **auth_ov) if auth_ov else self.auth,
            security=replace(self.security, **sec_ov) if sec_ov else self.security,
            privacy=replace(self.privacy, **priv_ov) if priv_ov else self.privacy,
            **top_ov,
        )


_config_instance: Optional[AppConfig] = None


def get_config(force_reload: bool = False) -> AppConfig:
    """Retrieve the singleton AppConfig instance."""
    global _config_instance
    if _config_instance is None or force_reload:
        _config_instance = AppConfig()
        _config_instance.ensure_directories()
    return _config_instance
