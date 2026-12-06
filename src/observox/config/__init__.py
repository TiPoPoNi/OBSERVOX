"""Configuration package for OBSERVOX."""

from observox.config.logging_config import get_logger, setup_logger
from observox.config.settings import (
    AgentConfig,
    AppConfig,
    AttendanceConfig,
    AudioConfig,
    FusionConfig,
    StorageConfig,
    VisionConfig,
    get_config,
)

__all__ = [
    "AgentConfig",
    "AppConfig",
    "AttendanceConfig",
    "AudioConfig",
    "FusionConfig",
    "StorageConfig",
    "VisionConfig",
    "get_config",
    "get_logger",
    "setup_logger",
]

