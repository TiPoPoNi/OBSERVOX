"""Workspace 4: Multimodal Analytics View Controller."""

from __future__ import annotations

import io
from typing import Any, Dict, List, Optional
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from observox.config.settings import AppConfig, get_config
from observox.database.repository import DatabaseManager
from observox.ui.components.charts import (
    build_activity_timeline_chart,
    build_constituent_contributions_chart,
    build_modality_signals_chart,
)
from observox.ui.components.selectors import session_selector
from observox.ui.styles.design_system import (
    STATUS_COLORS,
    get_themed_plotly_layout,
    render_alert_box,
    render_empty_state,
    render_section_heading,
)


def _rebin_scores(fusion_scores: List[Dict[str, Any]], bin_factor: int) -> List[Dict[str, Any]]:
    """Aggregate consecutive windows cleanly by bin_factor (1=native, 2=10s, 3=15s)."""
    if bin_factor <= 1 or len(fusion_scores) <= bin_factor:
        return fusion_scores
    binned = []
    for i in range(0, len(fusion_scores), bin_factor):
        chunk = fusion_scores[i : i + bin_factor]
        n = len(chunk)
        binned.append(
            {
                "window_start": chunk[0]["window_start"],
                "window_end": chunk[-1]["window_end"],
                "visual_presence": sum(float(c.get("visual_presence", 0.0)) for c in chunk) / n,
                "audio_activity": sum(float(c.get("audio_activity", 0.0)) for c in chunk) / n,
                "movement_level": sum(float(c.get("movement_level", 0.0)) for c in chunk) / n,
                "activity_score": sum(float(c.get("activity_score", 0.0)) for c in chunk) / n,
                "confidence": sum(float(c.get("confidence", 0.8)) for c in chunk) / n,
                "label": chunk[-1].get("label", "Aggregated"),
            }
        )
    return binned


def render_engagement_analytics(db: DatabaseManager, config: Optional[AppConfig] = None) -> None:
    """Render synchronized visual/acoustic timelines, missing-signal warnings, and contribution charts."""
    cfg = config or get_config()

    render_section_heading(
        title="Multimodal Analytics",
        subtitle="Synchronized visual presence, acoustic speech activity, movement indicators, and transparent point attribution.",
        badge_text="Observable Signals Only",
        badge_status="info",
    )

    st.info(
        "🔬 **Epistemic Limitation Notice** — Observable multimodal indicators (spatial movement, acoustic energy, presence ratio) "
        "do NOT measure or establish student learning quality, cognitive attention, emotional state, or intrinsic motivation."
    )

    sid = session_selector(db, label="Select Session to Analyze:", key="sel_sess_analytics")
    if not sid:
        return

    raw_scores = db.get_fusion_scores(sid)
    audio_metrics = db.get_audio_metrics(sid)

    if not raw_scores:
        render_empty_state(
            title="No Multimodal Signal Windows Recorded",
            description=f"Session `{sid}` has no synchronized fusion windows yet. Run or finalize a session in Session Studio.",
            icon="📈",
        )
        return

    # 1. Interactive Analysis Controls: Window Resolution, Time Filter, Minimum Confidence
    c_ctrl1, c_ctrl2, c_ctrl3 = st.columns([1, 2, 1])
    with c_ctrl1:
        bin_factor = st.selectbox(
            "Analysis Window Resolution",
            options=[1, 2, 3],
            format_func=lambda b: {1: "Native Window (5s)", 2: "Aggregated (10s)", 3: "Macro Trend (15s)"}[b],
            key="ana_bin_factor",
        )
    with c_ctrl2:
        max_end = max(float(f["window_end"]) for f in raw_scores)
        min_start = min(float(f["window_start"]) for f in raw_scores)
        if max_end > min_start:
            t_range = st.slider(
                "Session Time Range Filter (seconds)",
                min_value=float(min_start),
                max_value=float(max_end),
                value=(float(min_start), float(max_end)),
                key="ana_time_slider",
            )
        else:
            t_range = (min_start, max_end)
    with c_ctrl3:
        min_conf_filter = st.slider(
            "Min Window Confidence",
            min_value=0.0,
            max_value=0.95,
            value=0.0,
            step=0.05,
            key="ana_conf_filter",
        )

    filtered_raw = [
        f
        for f in raw_scores
        if float(f["window_end"]) >= t_range[0]
        and float(f["window_start"]) <= t_range[1]
        and float(f.get("confidence", 1.0)) >= min_conf_filter
    ]

    if not filtered_raw:
        st.warning("No windows match your selected time range and confidence threshold.")
        return

    fusion_scores = _rebin_scores(filtered_raw, bin_factor)

    # 2. Missing-Signal & Data Quality Diagnostics
    vis_active_windows = sum(1 for f in fusion_scores if float(f.get("visual_presence", 0.0)) > 0.0)
    aud_active_windows = sum(1 for f in fusion_scores if float(f.get("audio_activity", 0.0)) > 0.0)
    low_conf_windows = sum(1 for f in fusion_scores if float(f.get("confidence", 1.0)) < 0.65)
    high_noise_count = sum(1 for a in audio_metrics if str(a.get("noise_level", "")).lower() == "high")

    if vis_active_windows == 0 or (len(audio_metrics) == 0 and aud_active_windows == 0):
        missing_parts = []
        if vis_active_windows == 0:
            missing_parts.append("Visual presence (camera disconnected or no detections)")
        if len(audio_metrics) == 0 and aud_active_windows == 0:
            missing_parts.append("Acoustic signal (microphone unavailable or silent stream)")
        render_alert_box(
            title="Missing Modality Notice — Confidence Dynamically Reweighted",
            message=f"Missing stream(s): <b>{', '.join(missing_parts)}</b>. "
            f"The fusion engine automatically discounted window confidence to reflect partial observability.",
            level="warning",
            icon="⚠️",
        )
    elif low_conf_windows > 0 or high_noise_count > 0:
        render_alert_box(
            title="Data Quality Advisory",
            message=f"Low-confidence windows (<65%): <b>{low_conf_windows}</b> | "
            f"High ambient acoustic noise intervals: <b>{high_noise_count}</b>.",
            level="info",
            icon="ℹ️",
        )

    # 3. Session-Level Activity KPIs
    act_scores = [float(f["activity_score"]) for f in fusion_scores]
    mean_score = sum(act_scores) / len(act_scores)
    mean_conf = sum(float(f.get("confidence", 0.8)) for f in fusion_scores) / len(fusion_scores)
    mean_vis = sum(float(f.get("visual_presence", 0.0)) * 100 for f in fusion_scores) / len(fusion_scores)
    mean_aud = sum(float(f.get("audio_activity", 0.0)) * 100 for f in fusion_scores) / len(fusion_scores)

    k1, k2, k3, k4, k5 = st.columns(5)
    with k1:
        st.metric("Mean Activity Proxy", f"{mean_score:.1f} / 100")
    with k2:
        st.metric("Visual Coverage Mean", f"{mean_vis:.1f}%")
    with k3:
        st.metric("Acoustic Activity Mean", f"{mean_aud:.1f}%")
    with k4:
        st.metric("Signal Confidence", f"{int(mean_conf * 100)}%")
    with k5:
        st.metric("Analyzed Windows", len(fusion_scores))

    # 4. Charts
    times = [float(f["window_end"]) for f in fusion_scores]
    scores = [float(f["activity_score"]) for f in fusion_scores]
    vis_vals = [float(f.get("visual_presence", 0.0)) * 100 for f in fusion_scores]
    aud_vals = [float(f.get("audio_activity", 0.0)) * 100 for f in fusion_scores]
    mov_vals = [float(f.get("movement_level", 0.0)) * 100 for f in fusion_scores]

    st.plotly_chart(build_activity_timeline_chart(times, scores), use_container_width=True)

    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(
            build_modality_signals_chart(times, vis_vals, aud_vals, mov_vals), use_container_width=True
        )
    with c2:
        w_sum = max(
            1e-6,
            cfg.fusion.weight_visual_presence + cfg.fusion.weight_audio_activity + cfg.fusion.weight_movement,
        )
        w_v = cfg.fusion.weight_visual_presence / w_sum
        w_a = cfg.fusion.weight_audio_activity / w_sum
        w_m = cfg.fusion.weight_movement / w_sum

        c_vis = [v * w_v for v in vis_vals]
        c_aud = [a * w_a for a in aud_vals]
        c_mov = [m * w_m for m in mov_vals]
        st.plotly_chart(
            build_constituent_contributions_chart(times, c_vis, c_aud, c_mov), use_container_width=True
        )

    # Acoustic RMS Profile Chart (when raw acoustic metrics are available)
    if audio_metrics:
        a_times = [float(a.get("window_end", a.get("timestamp", 0.0))) for a in audio_metrics]
        a_rms = [float(a.get("rms_energy", 0.0)) for a in audio_metrics]
        fig_rms = go.Figure(
            go.Scatter(
                x=a_times,
                y=a_rms,
                mode="lines",
                fill="tozeroy",
                name="RMS Amplitude",
                line=dict(color=STATUS_COLORS["success"]["accent"], width=2),
                hovertemplate="Time: %{x:.1f}s<br>RMS Energy: %{y:.4f}<extra></extra>",
            )
        )
        fig_rms.update_layout(
            get_themed_plotly_layout(
                title="Acoustic RMS Energy Profile",
                height=240,
                xaxis_title="Session Time (seconds)",
                yaxis_title="RMS Amplitude",
                show_legend=False,
            )
        )
        st.plotly_chart(fig_rms, use_container_width=True)

    # 5. Window Ledger & Export
    st.markdown("##### Synchronized Window Telemetry Ledger")
    df_timeline = pd.DataFrame(
        [
            {
                "Interval": f"{f['window_start']:.1f}s – {f['window_end']:.1f}s",
                "Visual Presence": f"{float(f.get('visual_presence', 0.0)) * 100:.1f}%",
                "Audio Activity": f"{float(f.get('audio_activity', 0.0)) * 100:.1f}%",
                "Motion Ratio": f"{float(f.get('movement_level', 0.0)) * 100:.1f}%",
                "Activity Proxy": f"{float(f['activity_score']):.1f}",
                "Confidence": f"{int(float(f.get('confidence', 0.8)) * 100)}%",
                "Classification": f.get("label", "Moderate"),
            }
            for f in fusion_scores
        ]
    )
    st.dataframe(df_timeline, use_container_width=True, hide_index=True)

    csv_buf = io.StringIO()
    df_timeline.to_csv(csv_buf, index=False)
    st.download_button(
        label="📥 Export Multimodal Analytics (CSV)",
        data=csv_buf.getvalue(),
        file_name=f"multimodal_analytics_{sid}.csv",
        mime="text/csv",
    )


render_analytics_section = render_engagement_analytics
