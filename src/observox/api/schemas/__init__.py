"""Pydantic API Schemas package."""

from observox.api.schemas.analytics import (
    LongitudinalComparisonOut,
    MetricComparisonOut,
    SessionAnalyticsOut,
    TechnicalQualityOut,
)
from observox.api.schemas.attendance import AttendanceRecordOut, AttendanceSummaryOut, ParticipantMapIn
from observox.api.schemas.auth import TokenOut, UserLoginIn, UserOut, UserRegisterIn
from observox.api.schemas.common import APIResponse, HealthResponse, PaginatedResponse
from observox.api.schemas.recommendation import (
    FeedbackIn,
    FeedbackOut,
    FeedbackStatsOut,
    RecommendationOut,
)
from observox.api.schemas.session import (
    SessionCloseIn,
    SessionCreateIn,
    SessionOut,
    SessionUpdateStatusIn,
)

__all__ = [
    "APIResponse",
    "PaginatedResponse",
    "HealthResponse",
    "SessionCreateIn",
    "SessionUpdateStatusIn",
    "SessionCloseIn",
    "SessionOut",
    "ParticipantMapIn",
    "AttendanceRecordOut",
    "AttendanceSummaryOut",
    "RecommendationOut",
    "FeedbackIn",
    "FeedbackOut",
    "FeedbackStatsOut",
    "SessionAnalyticsOut",
    "TechnicalQualityOut",
    "MetricComparisonOut",
    "LongitudinalComparisonOut",
    "UserRegisterIn",
    "UserLoginIn",
    "TokenOut",
    "UserOut",
]

