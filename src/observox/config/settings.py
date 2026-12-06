"""Centralized application configuration settings.

Handles typed settings, directory resolution, environment variable defaults,
and runtime configuration overrides for all subsystems.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Dict, Optional

from dotenv import load_dotenv

# Resolve project root relative to configuration module
PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent.parent.parent

# Load local .env file if available
load_dotenv(PROJECT_ROOT / ".env")


@dataclass(frozen=True)
class StorageConfig:
    """Storage and filesystem path settings."""

    root_dir: Path = PROJECT_ROOT
    data_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "data")
    models_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "data" / "models")
    sessions_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "data" / "sessions")
    samples_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "data" / "samples")
    log_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "logs")
    database_path: Path = field(
        default_factory=lambda: Path(
            os.getenv("DATABASE_PATH", str(PROJECT_ROOT / "data" / "sessions" / "attendance.db"))
        )
    )

    @staticmethod
    def _resolve_default_model_path() -> Path:
        """Resolve the local MediaPipe face detection model path."""
        env_path = os.getenv("MODEL_PATH")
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

    camera_index: int = int(os.getenv("CAMERA_INDEX", "0"))
    frame_width: int = int(os.getenv("FRAME_WIDTH", "640"))
    frame_height: int = int(os.getenv("FRAME_HEIGHT", "480"))
    target_fps: int = int(os.getenv("TARGET_FPS", "15"))
    min_detection_confidence: float = float(os.getenv("DETECTION_CONFIDENCE_THRESHOLD", "0.5"))
    track_iou_threshold: float = float(os.getenv("TRACK_IOU_THRESHOLD", "0.3"))
    track_max_inactive_frames: int = int(os.getenv("TRACK_MAX_INACTIVE_FRAMES", "15"))
    max_disappearance_seconds: float = float(os.getenv("VISION_MAX_DISAPPEARANCE_SECONDS", "2.0"))


@dataclass(frozen=True)
class AudioConfig:
    """Audio capture, VAD, and acoustic signal processing parameters."""

    sample_rate: int = int(os.getenv("AUDIO_SAMPLE_RATE", "16000"))
    window_duration_seconds: float = float(os.getenv("AUDIO_WINDOW_SECONDS", "5.0"))
    rms_activity_threshold: float = float(os.getenv("AUDIO_RMS_THRESHOLD", "0.015"))
    zcr_activity_threshold: float = float(os.getenv("AUDIO_ZCR_THRESHOLD", "0.05"))
    silence_threshold: float = float(os.getenv("AUDIO_SILENCE_THRESHOLD", "0.005"))
    high_noise_threshold: float = float(os.getenv("AUDIO_HIGH_NOISE_THRESHOLD", "0.12"))


@dataclass(frozen=True)
class AttendanceConfig:
    """Presence-based attendance rules and thresholds."""

    min_presence_percentage: float = float(os.getenv("MIN_PRESENCE_PERCENTAGE", "75.0"))
    min_presence_duration_seconds: float = float(os.getenv("MIN_PRESENCE_DURATION_SECONDS", "300.0"))
    max_disappearance_seconds: float = float(os.getenv("MAX_DISAPPEARANCE_SECONDS", "30.0"))
    min_detection_quantum_seconds: float = float(os.getenv("MIN_DETECTION_QUANTUM_SECONDS", "1.0"))
    borderline_tolerance_percentage: float = float(os.getenv("BORDERLINE_TOLERANCE_PERCENTAGE", "10.0"))


@dataclass(frozen=True)
class FusionConfig:
    """Multimodal fusion scoring weights and confidence parameters."""

    window_duration_seconds: float = float(os.getenv("FUSION_WINDOW_SECONDS", "5.0"))
    weight_visual_presence: float = float(os.getenv("WEIGHT_VISUAL_PRESENCE", "0.4"))
    weight_audio_activity: float = float(os.getenv("WEIGHT_AUDIO_ACTIVITY", "0.4"))
    weight_movement: float = float(os.getenv("WEIGHT_MOVEMENT", "0.2"))
    low_activity_threshold: float = float(os.getenv("LOW_ACTIVITY_THRESHOLD", "30.0"))
    high_activity_threshold: float = float(os.getenv("HIGH_ACTIVITY_THRESHOLD", "70.0"))
    min_confidence_threshold: float = float(os.getenv("MIN_CONFIDENCE_THRESHOLD", "0.30"))


@dataclass(frozen=True)
class AgentConfig:
    """Pedagogical recommendation rule thresholds and cooldown settings."""

    sustained_low_threshold: float = float(os.getenv("AGENT_LOW_ACTIVITY_THRESHOLD", "30.0"))
    sustained_low_windows: int = int(os.getenv("AGENT_LOW_ACTIVITY_WINDOWS", "3"))
    high_noise_threshold: float = float(os.getenv("AGENT_HIGH_NOISE_THRESHOLD", "0.08"))
    high_interaction_audio: float = float(os.getenv("AGENT_HIGH_AUDIO_THRESHOLD", "60.0"))
    high_interaction_movement: float = float(os.getenv("AGENT_HIGH_MOVEMENT_THRESHOLD", "40.0"))
    reduced_visual_threshold: float = float(os.getenv("AGENT_REDUCED_VISUAL_THRESHOLD", "50.0"))
    prolonged_silence_windows: int = int(os.getenv("AGENT_SILENCE_WINDOWS", "4"))
    cooldown_seconds: float = float(os.getenv("AGENT_COOLDOWN_SECONDS", "30.0"))


@dataclass(frozen=True)
class ApiConfig:
    """Backend REST API server settings."""

    host: str = os.getenv("API_HOST", "127.0.0.1")
    port: int = int(os.getenv("API_PORT", "8000"))
    reload: bool = os.getenv("API_RELOAD", "false").lower() == "true"
    api_prefix: str = "/api/v1"
    rate_limit_per_minute: int = int(os.getenv("API_RATE_LIMIT", "120"))


@dataclass(frozen=True)
class AuthConfig:
    """Authentication and session security settings."""

    enabled: bool = os.getenv("AUTH_ENABLED", "false").lower() == "true"
    secret_key: str = os.getenv("AUTH_SECRET_KEY", "observox-development-secret-key-32b-min")
    token_expire_minutes: int = int(os.getenv("AUTH_TOKEN_EXPIRE_MINUTES", "1440"))
    algorithm: str = "HS256"


@dataclass(frozen=True)
class SecurityConfig:
    """Application and input security settings."""

    max_upload_size_mb: int = int(os.getenv("MAX_UPLOAD_SIZE_MB", "500"))
    max_audio_upload_size_mb: int = int(os.getenv("MAX_AUDIO_UPLOAD_SIZE_MB", "100"))
    max_csv_upload_size_mb: int = int(os.getenv("MAX_CSV_UPLOAD_SIZE_MB", "10"))
    allowed_video_extensions: tuple = (".mp4", ".avi", ".mov")
    allowed_audio_extensions: tuple = (".wav", ".mp3", ".flac", ".ogg")
    allowed_csv_extensions: tuple = (".csv",)
    redact_logs: bool = os.getenv("REDACT_LOGS", "true").lower() == "true"


@dataclass(frozen=True)
class PrivacyConfig:
    """Classroom privacy, biometric isolation, and retention controls."""

    require_explicit_consent: bool = os.getenv("REQUIRE_EXPLICIT_CONSENT", "true").lower() == "true"
    data_retention_days: int = int(os.getenv("DATA_RETENTION_DAYS", "30"))
    delete_raw_media_after_processing: bool = (
        os.getenv("DELETE_RAW_MEDIA_AFTER_PROCESSING", "true").lower() == "true"
    )
    anonymous_tracking_only: bool = True
    cloud_media_offloading: bool = False


@dataclass(frozen=True)
class AppConfig:
    """Top-level application settings container."""

    env: str = os.getenv("APP_ENV", "development")
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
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
    ) -> "AppConfig":
        """Return a new AppConfig instance with dynamic runtime overrides applied.

        Args:
            overrides: Optional dictionary mapping subsystem names to dictionary of overridden fields.
            vision_overrides: Optional dictionary of VisionConfig overrides.
            audio_overrides: Optional dictionary of AudioConfig overrides.
            attendance_overrides: Optional dictionary of AttendanceConfig overrides.
            fusion_overrides: Optional dictionary of FusionConfig overrides.
            agent_overrides: Optional dictionary of AgentConfig overrides.
            api_overrides: Optional dictionary of ApiConfig overrides.
            auth_overrides: Optional dictionary of AuthConfig overrides.
            security_overrides: Optional dictionary of SecurityConfig overrides.
            privacy_overrides: Optional dictionary of PrivacyConfig overrides.

        Returns:
            AppConfig: Cloned instance with overrides applied.
        """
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
        )


_config_instance: Optional[AppConfig] = None


def get_config(force_reload: bool = False) -> AppConfig:
    """Retrieve the singleton AppConfig instance.

    Args:
        force_reload: If True, re-instantiate configuration from current environment.

    Returns:
        AppConfig: The active application configuration instance.
    """
    global _config_instance
    if _config_instance is None or force_reload:
        _config_instance = AppConfig()
        _config_instance.ensure_directories()
    return _config_instance
