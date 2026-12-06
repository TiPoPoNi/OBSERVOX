"""Domain exceptions package."""

from observox.core.exceptions.observox_exceptions import (
    AudioExtractionError,
    AuthenticationError,
    AuthorizationError,
    ConfigurationError,
    ConflictError,
    DatabaseError,
    MediaProcessingError,
    ModelNotFoundError,
    NotFoundError,
    ObservoxError,
    SessionNotFoundError,
    ValidationError,
)

__all__ = [
    "AudioExtractionError",
    "AuthenticationError",
    "AuthorizationError",
    "ConfigurationError",
    "ConflictError",
    "DatabaseError",
    "MediaProcessingError",
    "ModelNotFoundError",
    "NotFoundError",
    "ObservoxError",
    "SessionNotFoundError",
    "ValidationError",
]
