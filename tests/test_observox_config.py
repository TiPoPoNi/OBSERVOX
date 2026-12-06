"""Unit tests for Observox configuration management and runtime overrides."""

from pathlib import Path
import pytest
from observox.config.settings import (
    AppConfig,
    StorageConfig,
    VisionConfig,
    AudioConfig,
    AttendanceConfig,
    FusionConfig,
    AgentConfig,
    get_config,
)


def test_default_config_initialization() -> None:
    """Verify default configuration loads with appropriate classroom parameters."""
    cfg = get_config()
    assert isinstance(cfg, AppConfig)
    assert cfg.vision.min_detection_confidence == pytest.approx(0.5)
    assert cfg.audio.sample_rate == 16000
    assert cfg.attendance.min_presence_percentage == pytest.approx(75.0)
    assert cfg.fusion.weight_visual_presence == pytest.approx(0.40)
    assert cfg.fusion.weight_audio_activity == pytest.approx(0.40)
    assert cfg.fusion.weight_movement == pytest.approx(0.20)
    assert cfg.agent.cooldown_seconds == pytest.approx(30.0)


def test_config_immutability_and_overrides() -> None:
    """Verify with_overrides returns a new modified configuration copy."""
    base_cfg = get_config()

    updated = base_cfg.with_overrides(
        vision_overrides={"min_detection_confidence": 0.85, "track_iou_threshold": 0.45},
        audio_overrides={"window_duration_seconds": 10.0},
        attendance_overrides={"min_presence_percentage": 80.0},
        fusion_overrides={"weight_visual_presence": 0.50},
        agent_overrides={"cooldown_seconds": 45.0},
    )

    # Base configuration remains unchanged
    assert base_cfg.vision.min_detection_confidence == pytest.approx(0.5)
    assert base_cfg.audio.window_duration_seconds == pytest.approx(5.0)

    # Updated configuration reflects overrides
    assert updated.vision.min_detection_confidence == pytest.approx(0.85)
    assert updated.vision.track_iou_threshold == pytest.approx(0.45)
    assert updated.audio.window_duration_seconds == pytest.approx(10.0)
    assert updated.attendance.min_presence_percentage == pytest.approx(80.0)
    assert updated.fusion.weight_visual_presence == pytest.approx(0.50)
    assert updated.agent.cooldown_seconds == pytest.approx(45.0)


def test_ensure_directories(tmp_path: Path) -> None:
    """Verify ensure_directories creates all required storage locations."""
    storage = StorageConfig(
        root_dir=tmp_path,
        data_dir=tmp_path / "data",
        models_dir=tmp_path / "data" / "models",
        sessions_dir=tmp_path / "data" / "sessions",
        samples_dir=tmp_path / "data" / "samples",
        log_dir=tmp_path / "logs",
        database_path=tmp_path / "data" / "sessions" / "test.db",
    )
    cfg = AppConfig(storage=storage)
    cfg.ensure_directories()

    assert (tmp_path / "data" / "models").exists()
    assert (tmp_path / "data" / "sessions").exists()
    assert (tmp_path / "data" / "samples").exists()
    assert (tmp_path / "logs").exists()
