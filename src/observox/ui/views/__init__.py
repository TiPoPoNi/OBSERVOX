"""OBSERVOX UI View Controllers for all 11 application workspaces."""

from __future__ import annotations

from observox.ui.views.analytics import render_analytics_section, render_engagement_analytics
from observox.ui.views.assistant import render_assistant_section
from observox.ui.views.attendance import render_attendance_section
from observox.ui.views.diagnostics import render_diagnostics_section
from observox.ui.views.history import render_history_section
from observox.ui.views.overview import render_dashboard_overview
from observox.ui.views.privacy import render_privacy_center
from observox.ui.views.reports import render_session_reports
from observox.ui.views.research import render_research_workspace
from observox.ui.views.session import render_session_section
from observox.ui.views.settings import render_settings_section
from observox.ui.views.suggestions import render_teaching_suggestions

__all__ = [
    "render_dashboard_overview",
    "render_session_section",
    "render_attendance_section",
    "render_analytics_section",
    "render_engagement_analytics",
    "render_assistant_section",
    "render_teaching_suggestions",
    "render_history_section",
    "render_session_reports",
    "render_research_workspace",
    "render_settings_section",
    "render_privacy_center",
    "render_diagnostics_section",
]
