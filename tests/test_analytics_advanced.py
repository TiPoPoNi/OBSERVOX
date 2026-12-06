"""Unit tests for Advanced Analytics, Longitudinal Trends, Visualizations, and Research Workspace (Phase 7).

Validates:
1. Extended session summaries with visual observation coverage and modality agreement.
2. Cross-session comparisons and incompatible session-type warnings.
3. Weekly and monthly longitudinal aggregations.
4. Instructor baseline profiling and sensor quality tracking.
5. Interactive Plotly figures (timeline, distribution, Gantt, scatter, comparison).
6. Research workspace dataset inspection and feature distribution profiling.
7. Experiment tracking and artifact export (CSV/JSON).
8. Full session reporting (CSV, structured JSON, printable HTML/PDF).
"""

from __future__ import annotations

import json
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import pytest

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
from observox.analytics.visualizations import (
    create_activity_distribution_chart,
    create_attendance_timeline_gantt,
    create_longitudinal_comparison_chart,
    create_modality_agreement_scatter,
    create_multimodal_timeline_chart,
)
from observox.database.repository import DatabaseManager
from observox.services.export_service import ExportService


@pytest.fixture
def populated_db(tmp_path: Path) -> DatabaseManager:
    """Provide a database with a generated synthetic demonstration session."""
    db = DatabaseManager(tmp_path / "analytics_test.db")
    generate_synthetic_demo_session(db, title="[TEST] Multimodal Analytics Session")
    return db


def test_session_analytics_extended_summary(populated_db: DatabaseManager) -> None:
    """Verify session summary compiles visual observation coverage, agreement, and technical quality."""
    sessions = populated_db.get_recent_sessions(limit=1)
    assert len(sessions) > 0
    session_id = sessions[0]["session_id"]

    summary = generate_session_summary(populated_db, session_id)

    assert summary["session_id"] == session_id
    assert "visual_observation_coverage_percentage" in summary["activity"]
    assert "mean_modality_agreement" in summary["activity"]
    assert "mean_signal_confidence" in summary["activity"]
    assert "technical_quality" in summary
    assert summary["technical_quality"]["sensor_confidence"] > 0.0
    assert "epistemic_disclaimer" in summary


def test_longitudinal_session_comparison_and_incompatible_warning() -> None:
    """Verify session comparison calculates metric deltas and flags incompatible session types."""
    sess_lecture = {
        "session_id": "sess_01",
        "session_type": "lecture",
        "duration_seconds": 3600.0,
        "activity": {"mean_activity_score": 55.0},
        "attendance": {"average_presence_percentage": 85.0},
        "recommendations": {"total": 2},
    }
    sess_exam = {
        "session_id": "sess_02",
        "session_type": "quiet_study_or_exam",
        "duration_seconds": 3600.0,
        "activity": {"mean_activity_score": 18.0},
        "attendance": {"average_presence_percentage": 92.0},
        "recommendations": {"total": 0},
    }

    comp = compare_sessions(sess_lecture, sess_exam)

    assert comp["is_compatible"] is False
    assert comp["compatibility_warning"] is not None
    assert "Incompatible session types" in comp["compatibility_warning"]
    assert comp["metrics"]["mean_activity_score"]["delta"] == -37.0
    assert comp["metrics"]["average_presence_percentage"]["delta"] == 7.0


def test_weekly_and_monthly_longitudinal_aggregations() -> None:
    """Verify longitudinal aggregation across calendar weeks and months."""
    sessions = [
        {
            "session_id": "sess_01",
            "start_time": "2026-11-02T10:00:00Z",
            "duration_seconds": 3600.0,
            "activity": {"mean_activity_score": 58.0},
            "attendance": {"average_presence_percentage": 88.0},
            "recommendations": {"total": 2},
        },
        {
            "session_id": "sess_02",
            "start_time": "2026-11-04T14:00:00Z",
            "duration_seconds": 3600.0,
            "activity": {"mean_activity_score": 62.0},
            "attendance": {"average_presence_percentage": 90.0},
            "recommendations": {"total": 1},
        },
    ]

    weekly = compute_weekly_summary(sessions)
    assert len(weekly) == 1
    assert weekly[0]["session_count"] == 2
    assert weekly[0]["total_observed_hours"] == 2.0
    assert weekly[0]["mean_activity_score"] == 60.0

    monthly = compute_monthly_summary(sessions)
    assert len(monthly) == 1
    assert monthly[0]["month"] == "2026-11"
    assert monthly[0]["session_count"] == 2


def test_instructor_baseline_and_quality_tracking() -> None:
    """Verify instructor baseline calculations and sensor recording quality trends."""
    sessions = [
        {
            "session_id": "sess_01",
            "instructor_id": "prof_smith",
            "activity": {"mean_activity_score": 60.0},
            "attendance": {"average_presence_percentage": 85.0},
            "acoustic": {"high_noise_windows": 1},
        },
        {
            "session_id": "sess_02",
            "instructor_id": "prof_smith",
            "activity": {"mean_activity_score": 70.0},
            "attendance": {"average_presence_percentage": 95.0},
            "acoustic": {"high_noise_windows": 3},
        },
    ]

    baseline = compute_instructor_baseline(sessions, "prof_smith")
    assert baseline["sessions_observed"] == 2
    assert baseline["baseline_activity_score"] == 65.0
    assert baseline["baseline_attendance_percentage"] == 90.0

    quality = track_recording_quality_trends(sessions)
    assert quality["total_sessions"] == 2
    assert quality["mean_high_noise_windows_per_session"] == 2.0


def test_plotly_visualizations_generation() -> None:
    """Verify all Plotly visualization functions generate valid figures with traces."""
    sample_timeline = [
        {"window_start": i * 5.0, "window_end": (i + 1) * 5.0, "activity_score": 50.0 + i, "visual_presence": 0.8, "audio_activity": 0.4, "movement_level": 0.2, "confidence": 0.95, "modality_agreement": 0.6}
        for i in range(10)
    ]

    fig_timeline = create_multimodal_timeline_chart(sample_timeline)
    assert isinstance(fig_timeline, go.Figure)
    assert len(fig_timeline.data) >= 3

    fig_dist = create_activity_distribution_chart(sample_timeline)
    assert isinstance(fig_dist, go.Figure)
    assert len(fig_dist.data) == 1

    records = [{"track_id": 1, "roster_name": "Alice", "presence_duration_seconds": 45.0, "status": "Present"}]
    fig_gantt = create_attendance_timeline_gantt(records, 50.0)
    assert isinstance(fig_gantt, go.Figure)
    assert len(fig_gantt.data) == 1

    fig_scatter = create_modality_agreement_scatter(sample_timeline)
    assert isinstance(fig_scatter, go.Figure)
    assert len(fig_scatter.data) == 2

    fig_comp = create_longitudinal_comparison_chart([
        {"title": "Lecture 1", "activity": {"mean_activity_score": 60.0}, "attendance": {"average_presence_percentage": 85.0}}
    ])
    assert isinstance(fig_comp, go.Figure)
    assert len(fig_comp.data) == 2


def test_research_workspace_inspection_and_distributions() -> None:
    """Verify research workspace dataset inspection and statistical distribution profiling."""
    workspace = ResearchWorkspace()
    df = pd.DataFrame({
        "session_id": ["sess_01"] * 5 + ["sess_02"] * 5,
        "target_pattern": ["lecture_presentation"] * 6 + ["interactive_discussion"] * 4,
        "vis_presence_ratio": np.linspace(0.5, 1.0, 10),
        "aud_activity_ratio": np.linspace(0.1, 0.9, 10),
    })

    audit = workspace.inspect_dataset(df)
    assert audit["total_samples"] == 10
    assert audit["unique_sessions"] == 2
    assert "vis_presence_ratio" in audit["feature_columns"]

    dist_df = workspace.compute_feature_distributions(df, feature_cols=["vis_presence_ratio", "aud_activity_ratio"])
    assert len(dist_df) == 2
    assert "mean" in dist_df.columns
    assert "skewness" in dist_df.columns
    assert "p25" in dist_df.columns


def test_research_workspace_experiment_tracking(tmp_path: Path) -> None:
    """Verify logging, retrieval, and CSV export of research experiments."""
    exp_log = tmp_path / "experiments.jsonl"
    workspace = ResearchWorkspace(experiment_log_path=exp_log)

    entry = workspace.log_experiment(
        experiment_id="exp-001",
        model_name="gradient_boosting",
        hyperparameters={"max_iter": 100},
        metrics={"accuracy": 0.965, "macro_f1": 0.958},
        notes="Baseline ensemble evaluation",
    )
    assert entry["experiment_id"] == "exp-001"
    assert len(workspace.get_experiments()) == 1

    csv_path = tmp_path / "experiments.csv"
    workspace.export_experiments_csv(csv_path)
    assert csv_path.exists()
    exp_df = pd.read_csv(csv_path)
    assert len(exp_df) == 1
    assert exp_df.iloc[0]["accuracy"] == 0.965


def test_export_service_html_json_and_csv(populated_db: DatabaseManager) -> None:
    """Verify ExportService generates HTML reports, JSON strings, and multi-section CSV."""
    sessions = populated_db.get_recent_sessions(limit=1)
    session_id = sessions[0]["session_id"]
    service = ExportService(populated_db)

    # 1. Full CSV
    csv_text = service.generate_full_session_csv(session_id)
    assert "=== OBSERVOX COMPLETE CLASSROOM OBSERVATION REPORT ===" in csv_text
    assert "=== ATTENDANCE RECORDS ===" in csv_text
    assert "=== MULTIMODAL ACTIVITY TIMELINE ===" in csv_text

    # 2. JSON Export
    json_text = service.generate_session_json(session_id)
    data = json.loads(json_text)
    assert data["session_id"] == session_id
    assert "attendance" in data

    # 3. HTML Report
    html_text = service.generate_html_report(session_id)
    assert "<!DOCTYPE html>" in html_text
    assert "OBSERVOX Classroom Observation Report" in html_text
    assert "Epistemic Notice:" in html_text

