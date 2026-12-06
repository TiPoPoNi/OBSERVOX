"""Session analytics, longitudinal trends, research workspace, and reporting package."""

from observox.analytics.longitudinal import (
    compare_sessions,
    compute_instructor_baseline,
    compute_monthly_summary,
    compute_weekly_summary,
    track_recording_quality_trends,
)
from observox.analytics.reporting import (
    export_attendance_csv,
    export_session_json,
    export_timeline_csv,
    generate_html_report,
    generate_synthetic_demo_session,
)
from observox.analytics.research import ResearchWorkspace
from observox.analytics.session_analytics import generate_session_summary
from observox.analytics.trends import count_overview_stats
from observox.analytics.visualizations import (
    create_activity_distribution_chart,
    create_attendance_timeline_gantt,
    create_longitudinal_comparison_chart,
    create_modality_agreement_scatter,
    create_multimodal_timeline_chart,
)

__all__ = [
    "generate_session_summary",
    "compare_sessions",
    "compute_weekly_summary",
    "compute_monthly_summary",
    "compute_instructor_baseline",
    "track_recording_quality_trends",
    "export_timeline_csv",
    "export_attendance_csv",
    "export_session_json",
    "generate_html_report",
    "generate_synthetic_demo_session",
    "count_overview_stats",
    "create_multimodal_timeline_chart",
    "create_activity_distribution_chart",
    "create_attendance_timeline_gantt",
    "create_modality_agreement_scatter",
    "create_longitudinal_comparison_chart",
    "ResearchWorkspace",
]
