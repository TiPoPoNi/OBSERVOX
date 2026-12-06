"""Structured logging configuration for OBSERVOX with automatic secret redaction.

Redacts passwords, authentication tokens, API keys, and Bearer authorization headers
from console and persistent file logs to prevent accidental credential leakage.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Optional

# Regex patterns matching sensitive credentials across logs
SENSITIVE_PATTERNS = [
    re.compile(r'(?i)(password|passwd|pwd|secret|token|api[_-]?key)\s*[:=]\s*[\'\"]?([^\s\'\",;]+)[\'\"]?'),
    re.compile(r'Bearer\s+[A-Za-z0-9\-_\.=]+'),
    re.compile(r'pbkdf2_sha256\$\d+\$[a-f0-9]+\$[a-f0-9]+'),
]


class SecretRedactingFormatter(logging.Formatter):
    """Logging Formatter that redacts sensitive credentials and tokens."""

    def format(self, record: logging.LogRecord) -> str:
        original = super().format(record)
        redacted = original
        for pattern in SENSITIVE_PATTERNS:
            if "Bearer" in pattern.pattern:
                redacted = pattern.sub("Bearer [REDACTED_TOKEN]", redacted)
            elif "pbkdf2" in pattern.pattern:
                redacted = pattern.sub("[REDACTED_PASSWORD_HASH]", redacted)
            else:
                redacted = pattern.sub(r"\1: [REDACTED]", redacted)
        return redacted


def setup_logger(
    name: str = "observox",
    log_level: str = "INFO",
    log_file: Optional[Path] = None,
) -> logging.Logger:
    """Set up and configure a named structured logger with secret redaction.

    Args:
        name: Name of the logger.
        log_level: Logging level as a string (DEBUG, INFO, WARNING, ERROR, CRITICAL).
        log_file: Optional path to write log output.

    Returns:
        logging.Logger: Configured logger instance.
    """
    logger = logging.getLogger(name)

    # Avoid adding multiple duplicate handlers if already configured
    if logger.handlers:
        return logger

    level = getattr(logging, log_level.upper(), logging.INFO)
    logger.setLevel(level)

    formatter = SecretRedactingFormatter(
        fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Console Handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # Optional File Handler
    if log_file:
        try:
            log_file.parent.mkdir(parents=True, exist_ok=True)
            file_handler = logging.FileHandler(str(log_file), encoding="utf-8")
            file_handler.setLevel(level)
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)
        except OSError as exc:
            logger.warning("Could not initialize log file %s: %s", log_file, exc)

    logger.propagate = False
    return logger


def get_logger(name: str = "observox") -> logging.Logger:
    """Retrieve or create a logger with standard settings.

    Args:
        name: Subsystem or module name.

    Returns:
        logging.Logger: The requested logger.
    """
    return logging.getLogger(name)
