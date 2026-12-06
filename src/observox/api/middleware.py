"""FastAPI Middlewares: Request Correlation IDs, Latency Timing, and Global Error Handling."""

from __future__ import annotations

import time
import uuid
from typing import Any, Callable
from fastapi import Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from observox.config.logging_config import get_logger
from observox.core.exceptions.base import (
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    NotFoundError,
    ObservoxError,
    ValidationError as DomainValidationError,
)
from observox.database.connection import get_current_iso_timestamp

logger = get_logger("observox.api.middleware")


class CorrelationIdMiddleware(BaseHTTPMiddleware):
    """Assigns or propagates an X-Request-ID correlation header across requests."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        corr_id = request.headers.get("X-Request-ID") or f"req-{uuid.uuid4().hex[:12]}"
        request.state.correlation_id = corr_id

        response = await call_next(request)
        response.headers["X-Request-ID"] = corr_id
        return response


class ProcessTimeMiddleware(BaseHTTPMiddleware):
    """Calculates server request execution duration in milliseconds."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        start_time = time.perf_counter()
        response = await call_next(request)
        process_time_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
        response.headers["X-Process-Time"] = f"{process_time_ms}ms"
        return response


def register_exception_handlers(app: Any) -> None:
    """Register uniform RFC 7807-style JSON error handlers on the FastAPI application."""

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        corr_id = getattr(request.state, "correlation_id", "unknown")
        errors = exc.errors()
        logger.warning("[%s] Validation error on %s: %s", corr_id, request.url.path, errors)
        return JSONResponse(
            status_code=422,
            content={
                "status": "error",
                "error": "Request validation failed",
                "detail": errors,
                "timestamp": get_current_iso_timestamp(),
                "correlation_id": corr_id,
            },
        )

    @app.exception_handler(NotFoundError)
    async def not_found_handler(request: Request, exc: NotFoundError) -> JSONResponse:
        corr_id = getattr(request.state, "correlation_id", "unknown")
        return JSONResponse(
            status_code=404,
            content={
                "status": "error",
                "error": "Resource not found",
                "detail": str(exc),
                "timestamp": get_current_iso_timestamp(),
                "correlation_id": corr_id,
            },
        )

    @app.exception_handler(ConflictError)
    async def conflict_handler(request: Request, exc: ConflictError) -> JSONResponse:
        corr_id = getattr(request.state, "correlation_id", "unknown")
        return JSONResponse(
            status_code=409,
            content={
                "status": "error",
                "error": "Resource conflict",
                "detail": str(exc),
                "timestamp": get_current_iso_timestamp(),
                "correlation_id": corr_id,
            },
        )

    @app.exception_handler(AuthenticationError)
    async def authentication_handler(request: Request, exc: AuthenticationError) -> JSONResponse:
        corr_id = getattr(request.state, "correlation_id", "unknown")
        return JSONResponse(
            status_code=401,
            headers={"WWW-Authenticate": "Bearer"},
            content={
                "status": "error",
                "error": "Authentication failed",
                "detail": str(exc),
                "timestamp": get_current_iso_timestamp(),
                "correlation_id": corr_id,
            },
        )

    @app.exception_handler(AuthorizationError)
    async def authorization_handler(request: Request, exc: AuthorizationError) -> JSONResponse:
        corr_id = getattr(request.state, "correlation_id", "unknown")
        return JSONResponse(
            status_code=403,
            content={
                "status": "error",
                "error": "Permission denied",
                "detail": str(exc),
                "timestamp": get_current_iso_timestamp(),
                "correlation_id": corr_id,
            },
        )

    @app.exception_handler(ObservoxError)
    async def domain_error_handler(request: Request, exc: ObservoxError) -> JSONResponse:
        corr_id = getattr(request.state, "correlation_id", "unknown")
        logger.error("[%s] Domain exception on %s: %s", corr_id, request.url.path, exc)
        return JSONResponse(
            status_code=400,
            content={
                "status": "error",
                "error": exc.__class__.__name__,
                "detail": str(exc),
                "timestamp": get_current_iso_timestamp(),
                "correlation_id": corr_id,
            },
        )

    @app.exception_handler(Exception)
    async def general_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        corr_id = getattr(request.state, "correlation_id", "unknown")
        logger.exception("[%s] Unhandled server error on %s: %s", corr_id, request.url.path, exc)
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "error": "Internal server error",
                "detail": "An unexpected error occurred. Please reference the correlation_id.",
                "timestamp": get_current_iso_timestamp(),
                "correlation_id": corr_id,
            },
        )

