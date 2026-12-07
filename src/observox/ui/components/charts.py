"""Plotly visualization charts for multimodal analytics, trends, and model diagnostics."""

from __future__ import annotations

from typing import List
import plotly.graph_objects as go
from observox.ui.styles.design_system import (
    COLOR_PRIMARY,
    STATUS_COLORS,
    get_themed_plotly_layout,
)


def build_activity_timeline_chart(
    times: List[float],
    scores: List[float],
) -> go.Figure:
    """Build multimodal activity timeline (0-100) with shaded activity zones."""
    fig = go.Figure()

    fig.add_hrect(
        y0=0,
        y1=30,
        fillcolor="#64748b",
        opacity=0.08,
        line_width=0,
        annotation_text="Low Activity (<30)",
        annotation_position="top left",
        annotation_font=dict(size=10, color="#64748b"),
    )
    fig.add_hrect(
        y0=30,
        y1=70,
        fillcolor="#10b981",
        opacity=0.08,
        line_width=0,
        annotation_text="Moderate Activity (30-70)",
        annotation_position="top left",
        annotation_font=dict(size=10, color="#059669"),
    )
    fig.add_hrect(
        y0=70,
        y1=100,
        fillcolor="#f59e0b",
        opacity=0.08,
        line_width=0,
        annotation_text="High Activity (>70)",
        annotation_position="top left",
        annotation_font=dict(size=10, color="#d97706"),
    )

    fig.add_trace(
        go.Scatter(
            x=times,
            y=scores,
            mode="lines+markers",
            name="Observable Activity Proxy",
            line=dict(color=COLOR_PRIMARY, width=2.5, shape="spline", smoothing=0.3),
            marker=dict(size=6, color=COLOR_PRIMARY),
            hovertemplate="Time: %{x:.1f}s<br>Activity Proxy: %{y:.1f}/100<extra></extra>",
        )
    )

    layout = get_themed_plotly_layout(
        title="Multimodal Classroom Activity Timeline (0–100 Physical Proxy)",
        height=320,
        xaxis_title="Session Elapsed Time (seconds)",
        yaxis_title="Activity Proxy (0–100)",
    )
    layout["yaxis"]["range"] = [0, 105]
    fig.update_layout(layout)
    return fig


def build_modality_signals_chart(
    times: List[float],
    vis_vals: List[float],
    aud_vals: List[float],
    mov_vals: List[float],
) -> go.Figure:
    """Build individual modality signal comparison line chart."""
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=times,
            y=vis_vals,
            name="Visual Presence %",
            line=dict(color=COLOR_PRIMARY, width=2),
            hovertemplate="Visual Presence: %{y:.1f}%<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=times,
            y=aud_vals,
            name="Acoustic Activity %",
            line=dict(color=STATUS_COLORS["success"]["accent"], width=2),
            hovertemplate="Audio Activity: %{y:.1f}%<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=times,
            y=mov_vals,
            name="Motion Ratio %",
            line=dict(color=STATUS_COLORS["warning"]["accent"], width=2, dash="dot"),
            hovertemplate="Motion Ratio: %{y:.1f}%<extra></extra>",
        )
    )

    layout = get_themed_plotly_layout(
        title="Synchronized Modality Trajectories",
        height=300,
        xaxis_title="Session Time (seconds)",
        yaxis_title="Normalized Ratio (%)",
    )
    layout["yaxis"]["range"] = [0, 105]
    fig.update_layout(layout)
    return fig


def build_constituent_contributions_chart(
    times: List[float],
    c_vis: List[float],
    c_aud: List[float],
    c_mov: List[float],
) -> go.Figure:
    """Build stacked bar chart showing constituent point attribution to the activity score."""
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=times,
            y=c_vis,
            name="Vision Points",
            marker_color=COLOR_PRIMARY,
            hovertemplate="Vision: +%{y:.1f} pts<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            x=times,
            y=c_aud,
            name="Audio Points",
            marker_color=STATUS_COLORS["success"]["accent"],
            hovertemplate="Audio: +%{y:.1f} pts<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            x=times,
            y=c_mov,
            name="Motion Points",
            marker_color=STATUS_COLORS["warning"]["accent"],
            hovertemplate="Motion: +%{y:.1f} pts<extra></extra>",
        )
    )

    layout = get_themed_plotly_layout(
        title="Constituent Score Attribution",
        height=300,
        xaxis_title="Session Time (seconds)",
        yaxis_title="Weighted Points",
    )
    layout["barmode"] = "stack"
    fig.update_layout(layout)
    return fig


def build_attendance_distribution_chart(
    present_cnt: int,
    insufficient_cnt: int,
    pending_cnt: int,
) -> go.Figure:
    """Build donut chart showing breakdown of attendance classifications."""
    labels = ["Present / Confirmed", "Insufficient Presence", "Pending Confirmation"]
    values = [present_cnt, insufficient_cnt, pending_cnt]
    colors = [
        STATUS_COLORS["success"]["accent"],
        STATUS_COLORS["danger"]["accent"],
        STATUS_COLORS["warning"]["accent"],
    ]

    fig = go.Figure(
        data=[
            go.Pie(
                labels=labels,
                values=values,
                hole=0.55,
                marker=dict(colors=colors, line=dict(color="#ffffff", width=2)),
                textinfo="value+percent",
                textposition="inside",
                hoverinfo="label+value+percent",
            )
        ]
    )

    layout = get_themed_plotly_layout(
        title="Attendance Status Breakdown",
        height=310,
        show_legend=True,
    )
    layout["margin"] = dict(l=20, r=20, t=44, b=64)
    layout["legend"] = dict(
        orientation="h", yanchor="top", y=-0.06, xanchor="center", x=0.5, font=dict(size=11)
    )
    fig.update_layout(layout)
    return fig


def build_feature_importance_chart(
    feature_names: List[str],
    importances: List[float],
) -> go.Figure:
    """Build horizontal bar chart for model feature importance in Research workspace."""
    paired = sorted(zip(feature_names, importances), key=lambda x: x[1])
    sorted_names = [p[0] for p in paired]
    sorted_vals = [p[1] for p in paired]

    fig = go.Figure(
        go.Bar(
            x=sorted_vals,
            y=sorted_names,
            orientation="h",
            marker=dict(
                color=COLOR_PRIMARY,
                line=dict(color=COLOR_PRIMARY, width=1),
            ),
            hovertemplate="Feature: %{y}<br>Importance: %{x:.4f}<extra></extra>",
        )
    )

    layout = get_themed_plotly_layout(
        title="Classifier Feature Importance Rankings",
        height=360,
        xaxis_title="Relative Feature Weight / Importance",
        yaxis_title=None,
        show_legend=False,
    )
    fig.update_layout(layout)
    return fig


def build_longitudinal_trend_chart(
    session_labels: List[str],
    presence_rates: List[float],
    activity_scores: List[float],
) -> go.Figure:
    """Build longitudinal comparison bar+line chart across historical sessions."""
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=session_labels,
            y=presence_rates,
            name="Avg Presence %",
            marker_color=STATUS_COLORS["success"]["accent"],
            opacity=0.85,
            hovertemplate="%{x}<br>Presence: %{y:.1f}%<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=session_labels,
            y=activity_scores,
            name="Mean Activity Proxy",
            mode="lines+markers",
            line=dict(color=COLOR_PRIMARY, width=2.5),
            marker=dict(size=7, color=COLOR_PRIMARY),
            hovertemplate="%{x}<br>Activity Proxy: %{y:.1f}/100<extra></extra>",
        )
    )

    layout = get_themed_plotly_layout(
        title="Cross-Session Attendance & Activity Trends",
        height=310,
        xaxis_title="Session",
        yaxis_title="Score / Percentage (0–100)",
    )
    layout["yaxis"]["range"] = [0, 105]
    fig.update_layout(layout)
    return fig
