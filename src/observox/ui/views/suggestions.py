"""Teaching suggestions view component (delegates to Intelligence Workspace)."""

from __future__ import annotations

from typing import Any
from observox.config.settings import AppConfig
from observox.database.repository import DatabaseManager
from observox.ui.views.analytics import render_engagement_analytics


def render_teaching_suggestions(db: DatabaseManager, config: AppConfig) -> None:
    """Render rule-based pedagogical suggestions and evidence cards."""
    render_engagement_analytics(db, config)
