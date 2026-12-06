"""Common Pydantic Schemas: standard API envelope, pagination, and health check."""

from __future__ import annotations

from typing import Any, Generic, List, Optional, TypeVar
from pydantic import BaseModel, Field

from observox.database.connection import get_current_iso_timestamp

T = TypeVar("T")


class APIResponse(BaseModel, Generic[T]):
    """Standardized RFC 7807-aligned API response wrapper."""

    status: str = Field(default="success", description="'success' or 'error'")
    data: Optional[T] = Field(default=None, description="Response payload")
    error: Optional[str] = Field(default=None, description="Human-readable error summary")
    detail: Optional[Any] = Field(default=None, description="Detailed validation or error information")
    timestamp: str = Field(default_factory=get_current_iso_timestamp, description="UTC ISO-8601 timestamp")
    correlation_id: Optional[str] = Field(default=None, description="Request tracking correlation ID")


class PaginatedResponse(BaseModel, Generic[T]):
    """Standard pagination envelope."""

    items: List[T] = Field(description="Page items")
    total: int = Field(description="Total item count across all pages")
    limit: int = Field(description="Items per page limit")
    offset: int = Field(description="Starting offset")
    has_more: bool = Field(description="True if additional pages exist")


class HealthResponse(BaseModel):
    """System health check schema."""

    status: str = Field(default="ok", description="'ok', 'degraded', or 'error'")
    timestamp: str = Field(default_factory=get_current_iso_timestamp)
    version: str = Field(default="1.0.0")
    database_status: str = Field(default="connected")
    database_latency_ms: float = Field(default=0.0)
    storage_status: str = Field(default="writable")
    uptime_seconds: float = Field(default=0.0)

