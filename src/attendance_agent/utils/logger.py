"""Logging configuration for Multimodal Attendance & Engagement Agent.

Backward-compatibility shim re-exporting logger configuration from observox.config.logging_config.
"""

from __future__ import annotations

from observox.config.logging_config import setup_logger, get_logger

__all__ = ["setup_logger", "get_logger"]
