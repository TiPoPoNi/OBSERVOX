"""Application configuration module.

Backward-compatibility shim re-exporting settings from observox.config.settings.
"""

from __future__ import annotations

from observox.config.settings import (
    PROJECT_ROOT,
    StorageConfig,
    VisionConfig,
    AudioConfig,
    AttendanceConfig,
    FusionConfig,
    AgentConfig,
    AppConfig,
    get_config,
)

__all__ = [
    "PROJECT_ROOT",
    "StorageConfig",
    "VisionConfig",
    "AudioConfig",
    "AttendanceConfig",
    "FusionConfig",
    "AgentConfig",
    "AppConfig",
    "get_config",
]
