"""System health check and diagnostic status endpoints."""

from __future__ import annotations

import time
from pathlib import Path
from fastapi import APIRouter, Depends, Request

from observox.api.dependencies import get_db
from observox.api.schemas.common import APIResponse, HealthResponse
from observox.config.settings import get_config
from observox.database.repository import DatabaseManager

router = APIRouter(tags=["Health & System"])


@router.get("/health", response_model=APIResponse[HealthResponse])
@router.get("/api/v1/health", response_model=APIResponse[HealthResponse])
def get_health_status(request: Request, db: DatabaseManager = Depends(get_db)) -> APIResponse[HealthResponse]:
    """Perform a deep health check verifying database latency and filesystem availability."""
    cfg = get_config()

    # 1. Measure DB ping latency
    db_status = "connected"
    latency_ms = 0.0
    try:
        t0 = time.perf_counter()
        db.sessions.fetch_one("SELECT 1;")
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    except Exception as exc:
        db_status = f"error: {exc}"

    # 2. Check storage accessibility
    storage_status = "writable"
    try:
        cfg.ensure_directories()
        test_file = cfg.storage.sessions_dir / ".health_check"
        test_file.write_text("ok", encoding="utf-8")
        test_file.unlink(missing_ok=True)
    except Exception as exc:
        storage_status = f"error: {exc}"

    # 3. Compute uptime
    start_time = getattr(request.app.state, "start_time", time.time())
    uptime = round(time.time() - start_time, 1)

    overall_status = "ok" if (db_status == "connected" and storage_status == "writable") else "degraded"

    data = HealthResponse(
        status=overall_status,
        version="1.0.0",
        database_status=db_status,
        database_latency_ms=latency_ms,
        storage_status=storage_status,
        uptime_seconds=uptime,
    )

    return APIResponse(
        status="success",
        data=data,
        correlation_id=getattr(request.state, "correlation_id", None),
    )

