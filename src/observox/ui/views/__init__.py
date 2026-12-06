"""OBSERVOX UI View Controllers for the 7 primary application workspaces."""

from observox.ui.views.analytics import render_analytics_section, render_engagement_analytics
from observox.ui.views.attendance import render_attendance_section
from observox.ui.views.overview import render_dashboard_overview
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
    "render_teaching_suggestions",
    "render_research_workspace",
    "render_session_reports",
    "render_settings_section",
]
