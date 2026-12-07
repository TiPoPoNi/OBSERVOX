"""Modular Repositories for Database Domain Entities."""

from observox.database.repositories.attendance import AttendanceRepository
from observox.database.repositories.audit import AuditRepository
from observox.database.repositories.base import BaseRepository
from observox.database.repositories.feedback import FeedbackRepository
from observox.database.repositories.model import ModelRepository
from observox.database.repositories.observation import (
    AudioRepository,
    FusionRepository,
    RecommendationRepository,
    TrackingRepository,
)
from observox.database.repositories.session import SessionRepository
from observox.database.repositories.user import UserRepository

__all__ = [
    "BaseRepository",
    "SessionRepository",
    "AttendanceRepository",
    "TrackingRepository",
    "AudioRepository",
    "FusionRepository",
    "RecommendationRepository",
    "FeedbackRepository",
    "ModelRepository",
    "AuditRepository",
    "UserRepository",
]

