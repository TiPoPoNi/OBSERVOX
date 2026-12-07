"""Teaching suggestions view component (delegates to dedicated AI Teaching Assistant workspace)."""

from __future__ import annotations

from observox.config.settings import AppConfig
from observox.database.repository import DatabaseManager
from observox.ui.views.assistant import render_assistant_section


def render_teaching_suggestions(db: DatabaseManager, config: AppConfig) -> None:
    """Render rule-based pedagogical suggestions, evidence cards, and feedback."""
    render_assistant_section(db, config)
