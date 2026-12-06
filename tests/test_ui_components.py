"""Tests for OBSERVOX UI components and design system tokens."""

from __future__ import annotations

import plotly.graph_objects as go
import pytest

from observox.ui.components.charts import (
    build_activity_timeline_chart,
    build_attendance_distribution_chart,
    build_constituent_contributions_chart,
    build_feature_importance_chart,
    build_modality_signals_chart,
)
from observox.ui.styles.design_system import (
    COLOR_BG_CARD,
    COLOR_BORDER_SUBTLE,
    COLOR_PRIMARY,
    COLOR_TEXT_PRIMARY,
    STATUS_COLORS,
    get_themed_plotly_layout,
    render_status_badge,
)


def test_design_tokens_consistency() -> None:
    """Verify that core design system color tokens are non-empty and well-formed."""
    assert COLOR_PRIMARY.startswith("#")
    assert COLOR_TEXT_PRIMARY.startswith("#")
    assert COLOR_BG_CARD.startswith("#")
    assert COLOR_BORDER_SUBTLE.startswith("#")

    for status_key in ["success", "warning", "danger", "info", "neutral"]:
        assert status_key in STATUS_COLORS
        status_theme = STATUS_COLORS[status_key]
        assert "text" in status_theme
        assert "bg" in status_theme
        assert "border" in status_theme
        assert "accent" in status_theme


def test_render_status_badge() -> None:
    """Verify status badge HTML generation with semantic tags."""
    badge_html = render_status_badge("Active", "danger")
    assert "Active" in badge_html
    assert STATUS_COLORS["danger"]["text"] in badge_html
    assert STATUS_COLORS["danger"]["bg"] in badge_html

    # Unknown status should fall back to neutral
    fallback_badge = render_status_badge("Custom", "unknown_status")
    assert "Custom" in fallback_badge
    assert STATUS_COLORS["neutral"]["text"] in fallback_badge


def test_themed_plotly_layout() -> None:
    """Verify consistent Plotly chart layout properties."""
    layout = get_themed_plotly_layout(
        title="Test Timeline",
        height=350,
        xaxis_title="Time (s)",
        yaxis_title="Score",
    )
    assert layout["height"] == 350
    assert layout["paper_bgcolor"] == "rgba(0,0,0,0)"
    assert layout["plot_bgcolor"] == "rgba(0,0,0,0)"
    assert layout["xaxis"]["gridcolor"] == COLOR_BORDER_SUBTLE
    assert layout["yaxis"]["gridcolor"] == COLOR_BORDER_SUBTLE
    assert "Test Timeline" in layout["title"]["text"]


def test_build_activity_timeline_chart() -> None:
    """Verify activity timeline figure generation."""
    times = [0.0, 5.0, 10.0, 15.0]
    scores = [25.0, 45.0, 75.0, 60.0]
    fig = build_activity_timeline_chart(times, scores)
    assert isinstance(fig, go.Figure)
    assert len(fig.data) == 1
    assert list(fig.data[0].x) == times
    assert list(fig.data[0].y) == scores


def test_build_modality_signals_chart() -> None:
    """Verify multi-trace modality signal chart generation."""
    times = [0.0, 5.0, 10.0]
    vis = [80.0, 85.0, 90.0]
    aud = [40.0, 60.0, 70.0]
    mov = [15.0, 20.0, 25.0]
    fig = build_modality_signals_chart(times, vis, aud, mov)
    assert isinstance(fig, go.Figure)
    assert len(fig.data) == 3


def test_build_constituent_contributions_chart() -> None:
    """Verify stacked contribution bar chart generation."""
    times = [0.0, 5.0, 10.0]
    c_vis = [35.0, 40.0, 45.0]
    c_aud = [20.0, 25.0, 30.0]
    c_mov = [5.0, 10.0, 8.0]
    fig = build_constituent_contributions_chart(times, c_vis, c_aud, c_mov)
    assert isinstance(fig, go.Figure)
    assert len(fig.data) == 3
    assert fig.layout.barmode == "stack"


def test_build_attendance_distribution_chart() -> None:
    """Verify attendance breakdown donut chart generation."""
    fig = build_attendance_distribution_chart(present_cnt=18, insufficient_cnt=2, pending_cnt=1)
    assert isinstance(fig, go.Figure)
    assert len(fig.data) == 1
    assert fig.data[0].hole == 0.55
    assert list(fig.data[0].values) == [18, 2, 1]


def test_build_feature_importance_chart() -> None:
    """Verify ML feature importance horizontal bar chart generation."""
    names = ["speech_ratio", "presence", "motion"]
    importances = [0.5, 0.3, 0.2]
    fig = build_feature_importance_chart(names, importances)
    assert isinstance(fig, go.Figure)
    assert len(fig.data) == 1
    assert fig.data[0].orientation == "h"

