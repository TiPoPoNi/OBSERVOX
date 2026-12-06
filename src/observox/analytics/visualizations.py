"""Interactive Plotly visualizations for multimodal session and longitudinal analytics.

Generates clean, evidence-based, publication-quality figures without misleading
axes, clutter, or decorative noise. Avoids individual cognitive/emotional speculation.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots


def create_multimodal_timeline_chart(timeline: List[Dict[str, Any]]) -> go.Figure:
    """Create a synchronized 3-tier timeline chart of multimodal signals and confidence.

    Args:
        timeline: List of window dictionaries containing window_start, window_end,
                  activity_score, visual_presence, audio_activity, confidence, and agreement.

    Returns:
        go.Figure: Interactive multi-tier Plotly figure.
    """
    if not timeline:
        fig = go.Figure()
        fig.update_layout(title="No activity timeline data available.")
        return fig

    df = pd.DataFrame(timeline)
    times = [(w.get("window_start", 0.0) + w.get("window_end", 5.0)) / 2.0 for w in timeline]

    fig = make_subplots(
        rows=3,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.08,
        subplot_titles=(
            "Classroom Activity Index (0–100) & Modality Agreement",
            "Constituent Physical Signals (Visual Coverage vs. Acoustic Participation)",
            "Signal Confidence & Diagnostic Alerts",
        ),
        row_heights=[0.45, 0.35, 0.20],
    )

    # 1. Activity Index & Modality Agreement
    act_scores = df.get("activity_score", df.get("classroom_activity_index", [0.0] * len(df)))
    fig.add_trace(
        go.Scatter(
            x=times,
            y=act_scores,
            mode="lines+markers",
            name="Activity Index",
            line=dict(color="#2563eb", width=2.5),
            marker=dict(size=5),
            hovertemplate="Time: %{x:.1f}s<br>Activity: %{y:.1f}/100<extra></extra>",
        ),
        row=1,
        col=1,
    )

    # Modality agreement line
    if "modality_agreement" in df.columns:
        agreements = df["modality_agreement"] * 100.0
        fig.add_trace(
            go.Scatter(
                x=times,
                y=agreements,
                mode="lines",
                name="Modality Agreement %",
                line=dict(color="#10b981", width=1.5, dash="dash"),
                hovertemplate="Time: %{x:.1f}s<br>Agreement: %{y:.1f}%<extra></extra>",
            ),
            row=1,
            col=1,
        )

    # Activity threshold guidelines
    fig.add_hline(y=30.0, line_dash="dot", line_color="#f59e0b", annotation_text="Low Activity Boundary (30)", row=1, col=1)
    fig.add_hline(y=70.0, line_dash="dot", line_color="#8b5cf6", annotation_text="High Activity Boundary (70)", row=1, col=1)

    # 2. Constituent Signals: Visual Coverage vs Audio Activity
    vis_vals = df["visual_presence"] * 100.0 if "visual_presence" in df else [0.0] * len(df)
    aud_vals = df["audio_activity"] * 100.0 if "audio_activity" in df else [0.0] * len(df)
    mov_vals = df["movement_level"] * 100.0 if "movement_level" in df else [0.0] * len(df)

    fig.add_trace(
        go.Scatter(
            x=times,
            y=vis_vals,
            mode="lines",
            name="Visual Coverage %",
            line=dict(color="#3b82f6", width=2),
            hovertemplate="Time: %{x:.1f}s<br>Visual Presence: %{y:.1f}%<extra></extra>",
        ),
        row=2,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=times,
            y=aud_vals,
            mode="lines",
            name="Acoustic Participation %",
            line=dict(color="#f97316", width=2),
            hovertemplate="Time: %{x:.1f}s<br>Acoustic Activity: %{y:.1f}%<extra></extra>",
        ),
        row=2,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=times,
            y=mov_vals,
            mode="lines",
            name="Physical Motion %",
            line=dict(color="#9ca3af", width=1.5, dash="dot"),
            hovertemplate="Time: %{x:.1f}s<br>Motion: %{y:.1f}%<extra></extra>",
        ),
        row=2,
        col=1,
    )

    # 3. Signal Confidence
    conf_vals = df["confidence"] * 100.0 if "confidence" in df else [100.0] * len(df)
    fig.add_trace(
        go.Scatter(
            x=times,
            y=conf_vals,
            mode="lines",
            name="Signal Confidence %",
            line=dict(color="#059669", width=1.5),
            fill="tozeroy",
            fillcolor="rgba(16, 185, 129, 0.15)",
            hovertemplate="Time: %{x:.1f}s<br>Confidence: %{y:.1f}%<extra></extra>",
        ),
        row=3,
        col=1,
    )

    # Anomaly markers if present
    if "is_anomaly" in df.columns:
        anom_mask = df["is_anomaly"] == 1
        if anom_mask.any():
            anom_times = [times[i] for i, m in enumerate(anom_mask) if m]
            anom_y = [conf_vals.iloc[i] if hasattr(conf_vals, "iloc") else conf_vals[i] for i, m in enumerate(anom_mask) if m]
            fig.add_trace(
                go.Scatter(
                    x=anom_times,
                    y=anom_y,
                    mode="markers",
                    name="Sensor Anomaly",
                    marker=dict(color="#ef4444", size=9, symbol="triangle-up"),
                    hovertemplate="Time: %{x:.1f}s<br>Sensor Anomaly Detected<extra></extra>",
                ),
                row=3,
                col=1,
            )

    fig.update_layout(
        height=680,
        title_text="Synchronized Multimodal Classroom Observation Timeline",
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=-0.15, xanchor="center", x=0.5),
        margin=dict(l=50, r=40, t=70, b=60),
    )
    fig.update_xaxes(title_text="Session Timeline (Seconds)", row=3, col=1)
    fig.update_yaxes(range=[0, 105], row=1, col=1)
    fig.update_yaxes(range=[0, 105], row=2, col=1)
    fig.update_yaxes(range=[0, 105], row=3, col=1)

    return fig


def create_activity_distribution_chart(timeline: List[Dict[str, Any]]) -> go.Figure:
    """Create an activity score distribution histogram with mean/median indicators.

    Args:
        timeline: List of window dictionaries.

    Returns:
        go.Figure: Distribution figure.
    """
    if not timeline:
        fig = go.Figure()
        fig.update_layout(title="No activity data available.")
        return fig

    scores = [float(w.get("activity_score", 0.0)) for w in timeline]
    mean_val = float(np.mean(scores))
    median_val = float(np.median(scores))

    fig = go.Figure()
    fig.add_trace(
        go.Histogram(
            x=scores,
            nbinsx=15,
            marker_color="#3b82f6",
            opacity=0.75,
            name="Observed Windows",
            hovertemplate="Score Bin: %{x}<br>Window Count: %{y}<extra></extra>",
        )
    )

    fig.add_vline(x=mean_val, line_dash="dash", line_color="#ef4444", annotation_text=f"Mean: {mean_val:.1f}")
    fig.add_vline(x=median_val, line_dash="dot", line_color="#10b981", annotation_text=f"Median: {median_val:.1f}")

    fig.update_layout(
        title="Classroom Activity Index Distribution Across Session",
        xaxis_title="Activity Index (0–100)",
        yaxis_title="Number of 5-Second Windows",
        bargap=0.08,
        height=380,
        margin=dict(l=50, r=40, t=60, b=50),
    )
    return fig


def create_attendance_timeline_gantt(
    attendance_records: List[Dict[str, Any]],
    session_duration_seconds: float = 600.0,
) -> go.Figure:
    """Create a Gantt-style presence duration chart for anonymized participant tracks.

    Args:
        attendance_records: List of attendance dictionaries from database.
        session_duration_seconds: Total duration of session.

    Returns:
        go.Figure: Horizontal presence duration bar chart.
    """
    if not attendance_records:
        fig = go.Figure()
        fig.update_layout(title="No attendance records available.")
        return fig

    fig = go.Figure()

    # Sort participants by track_id or roster_name
    records = sorted(attendance_records, key=lambda r: int(r.get("track_id", 0)))
    y_labels = [f"Track #{r.get('track_id', '?')} ({r.get('roster_name', 'Anonymous')[:15]})" for r in records]

    # Present durations
    durations = [float(r.get("presence_duration_seconds", 0.0)) for r in records]
    percentages = [float(r.get("presence_percentage", 0.0)) for r in records]

    colors = []
    for r in records:
        status = r.get("status", "").lower()
        if "present" in status and "insufficient" not in status:
            colors.append("#10b981")
        elif "insufficient" in status or "pending" in status:
            colors.append("#f59e0b")
        else:
            colors.append("#ef4444")

    fig.add_trace(
        go.Bar(
            y=y_labels,
            x=durations,
            orientation="h",
            marker_color=colors,
            hovertemplate="Attendee: %{y}<br>Observed Duration: %{x:.1f}s<extra></extra>",
        )
    )

    fig.add_vline(
        x=session_duration_seconds,
        line_dash="dot",
        line_color="#6b7280",
        annotation_text="Session Boundary",
    )

    fig.update_layout(
        title="Participant Observed Presence Duration",
        xaxis_title="Observed Presence Duration (Seconds)",
        yaxis_title="Attendee Tracks",
        height=max(360, len(records) * 32),
        margin=dict(l=160, r=40, t=60, b=50),
    )
    return fig


def create_modality_agreement_scatter(timeline: List[Dict[str, Any]]) -> go.Figure:
    """Create a scatter plot of Visual Coverage vs. Acoustic Participation.

    Args:
        timeline: List of window dictionaries.

    Returns:
        go.Figure: Modality agreement scatter plot.
    """
    if not timeline:
        fig = go.Figure()
        fig.update_layout(title="No timeline data available.")
        return fig

    vis = [float(w.get("visual_presence", 0.0)) * 100.0 for w in timeline]
    aud = [float(w.get("audio_activity", 0.0)) * 100.0 for w in timeline]
    act = [float(w.get("activity_score", 0.0)) for w in timeline]

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=vis,
            y=aud,
            mode="markers",
            marker=dict(
                size=8,
                color=act,
                colorscale="Viridis",
                showscale=True,
                colorbar=dict(title="Activity Index"),
            ),
            hovertemplate="Visual Coverage: %{x:.1f}%<br>Acoustic Activity: %{y:.1f}%<br>Activity Score: %{marker.color:.1f}<extra></extra>",
        )
    )

    # 45-degree parity line
    fig.add_trace(
        go.Scatter(
            x=[0, 100],
            y=[0, 100],
            mode="lines",
            line=dict(color="#9ca3af", dash="dash"),
            name="Consensus Line",
        )
    )

    fig.update_layout(
        title="Cross-Modal Agreement: Visual Coverage vs. Acoustic Participation",
        xaxis_title="Visual Coverage (%)",
        yaxis_title="Acoustic Participation (%)",
        xaxis=dict(range=[0, 105]),
        yaxis=dict(range=[0, 105]),
        height=420,
        margin=dict(l=50, r=40, t=60, b=50),
    )
    return fig


def create_longitudinal_comparison_chart(sessions: List[Dict[str, Any]]) -> go.Figure:
    """Create a longitudinal comparison bar chart comparing activity and attendance across sessions.

    Args:
        sessions: List of session summary dictionaries.

    Returns:
        go.Figure: Comparative bar chart.
    """
    if not sessions:
        fig = go.Figure()
        fig.update_layout(title="No session history available.")
        return fig

    titles = [s.get("title", s.get("session_id", "?"))[:20] for s in sessions]
    activity_scores = [float(s.get("activity", {}).get("mean_activity_score", 0.0)) for s in sessions]
    attendances = [float(s.get("attendance", {}).get("average_presence_percentage", 0.0)) for s in sessions]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=titles,
            y=activity_scores,
            name="Mean Activity Score (0–100)",
            marker_color="#2563eb",
        )
    )
    fig.add_trace(
        go.Bar(
            x=titles,
            y=attendances,
            name="Average Attendance (%)",
            marker_color="#10b981",
        )
    )

    fig.update_layout(
        barmode="group",
        title="Longitudinal Cross-Session Comparison",
        xaxis_title="Session",
        yaxis_title="Metric Value",
        yaxis=dict(range=[0, 105]),
        height=420,
        legend=dict(orientation="h", yanchor="bottom", y=-0.25, xanchor="center", x=0.5),
        margin=dict(l=50, r=40, t=60, b=70),
    )
    return fig

