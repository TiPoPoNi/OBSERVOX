"""FastAPI Application Factory for OBSERVOX Backend Services."""

from __future__ import annotations

import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncGenerator, Optional
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from observox.api.middleware import CorrelationIdMiddleware, ProcessTimeMiddleware, register_exception_handlers
from observox.api.routes import (
    analytics_router,
    attendance_router,
    audit_router,
    auth_router,
    health_router,
    recommendations_router,
    reports_router,
    sessions_router,
)
from observox.config.logging_config import get_logger
from observox.config.settings import get_config
from observox.database.migrations.runner import MigrationRunner
from observox.database.repository import DatabaseManager

logger = get_logger("observox.api.app")


def create_app(
    db_path: Optional[Path | str] = None,
    config_overrides: Optional[dict] = None,
) -> FastAPI:
    """Create and configure an enterprise FastAPI application instance.

    Args:
        db_path: Optional custom path to SQLite database. Defaults to config database_path.
        config_overrides: Optional runtime dictionary overrides for AppConfig.

    Returns:
        FastAPI: Fully configured ASGI application.
    """
    cfg = get_config()
    if config_overrides:
        cfg = cfg.with_overrides(config_overrides)

    effective_db_path = Path(db_path) if db_path else cfg.storage.database_path

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
        # --- Startup Lifecycle ---
        logger.info("Initializing OBSERVOX FastAPI service...")
        cfg.ensure_directories()

        # 1. Apply database migrations
        runner = MigrationRunner(effective_db_path)
        applied = runner.apply_all()
        if applied:
            logger.info("Applied database migrations on startup: %s", applied)
        logger.info("Database schema version is at %d", runner.current_version())

        # 2. Attach initialized database and runtime state
        app.state.db = DatabaseManager(effective_db_path)
        app.state.start_time = time.time()
        logger.info("OBSERVOX Backend API started successfully on PID %s", time.time())

        yield

        # --- Shutdown Lifecycle ---
        logger.info("Gracefully shutting down OBSERVOX FastAPI service...")

    app = FastAPI(
        title="OBSERVOX Classroom Intelligence & Multimodal Analytics API",
        description=(
            "Enterprise backend REST API for multimodal attendance tracking, "
            "acoustic and visual synchronized timeline analytics, pedagogical decision "
            "support, and longitudinal educational research."
        ),
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # Attach middlewares
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(CorrelationIdMiddleware)
    app.add_middleware(ProcessTimeMiddleware)

    # Register error handlers
    register_exception_handlers(app)

    # Include route groups
    app.include_router(health_router)
    app.include_router(sessions_router)
    app.include_router(attendance_router)
    app.include_router(analytics_router)
    app.include_router(reports_router)
    app.include_router(recommendations_router)
    app.include_router(auth_router)
    app.include_router(audit_router)

    return app


# Default ASGI application entry point
app = create_app()

