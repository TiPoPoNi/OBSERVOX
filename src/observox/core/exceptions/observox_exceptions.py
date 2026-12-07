"""Custom domain exceptions for OBSERVOX."""

from __future__ import annotations


class ObservoxError(Exception):
    """Base exception for all domain errors within OBSERVOX."""
    pass


class NotFoundError(ObservoxError):
    """Raised when a requested resource is not found."""
    pass


class SessionNotFoundError(NotFoundError):
    """Raised when a queried session identifier does not exist."""
    pass


class ConflictError(ObservoxError):
    """Raised when a resource creation or update conflicts with existing state."""
    pass


class AuthenticationError(ObservoxError):
    """Raised when authentication credentials are missing or invalid."""
    pass


class AuthorizationError(ObservoxError):
    """Raised when an authenticated actor lacks permissions for an operation."""
    pass


class ModelNotFoundError(ObservoxError, FileNotFoundError):
    """Raised when offline machine learning model weights are not found locally."""
    pass


class MediaProcessingError(ObservoxError):
    """Raised when video capture, decoding, or audio extraction fails."""
    pass


class VideoSourceError(MediaProcessingError):
    """Raised when camera or video file source cannot be accessed."""
    pass


class AudioProcessingError(MediaProcessingError):
    """Raised when audio capture or feature extraction fails."""
    pass


class AudioExtractionError(MediaProcessingError):
    """Raised when audio track extraction from video fails."""
    pass


class DatabaseError(ObservoxError):
    """Raised when a database transaction or integrity violation occurs."""
    pass


class ConfigurationError(ObservoxError):
    """Raised when invalid configuration parameters are provided."""
    pass


class ValidationError(ObservoxError, ValueError):
    """Raised when input parameters fail domain validation rules."""
    pass
