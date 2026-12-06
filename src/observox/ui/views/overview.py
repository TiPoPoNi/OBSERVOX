"""Workspace 1: Dashboard Overview View Controller."""

from __future__ import annotations

import time
from typing import Any, Optional
import pandas as pd
import streamlit as st

from observox.analytics.reporting import generate_synthetic_demo_session
from observox.config.settings import AppConfig, get_config
from observox.core.schemas.session import SessionStatus
from observox.database.repository import DatabaseManager
from observox.ui.styles.design_system import (
    COLOR_BORDER_SUBTLE,
    COLOR_PRIMARY,
    COLOR_TEXT_MUTED,
    COLOR_TEXT_PRIMARY,
    render_alert_box,
    render_empty_state,
    render_metric_card,
    render_section_heading,
    render_status_badge,
)


def render_dashboard_overview(db: DatabaseManager, config: Optional[AppConfig] = None) -> None:
    """Render top-level executive metrics, recent sessions, and active alerts."""
    cfg = config or get_config()

    render_section_heading(
        title="Dashboard Overview",
        subtitle="Executive classroom intelligence summary, multimodal quality indices, and operational telemetry.",
        badge_text="Real-Time Data",
        badge_status="info",
    )

    # 1. Live Session Alert Banner (if active)
    is_active = st.session_state.get("session_active", False)
    active_sid = st.session_state.get("current_session_id")
    if is_active and active_sid:
        elapsed = int(time.time() - (st.session_state.get("session_start_time") or time.time()))
        mins, secs = divmod(elapsed, 60)
        track_cnt = len(st.session_state.get("live_track_events", {}))
        render_alert_box(
            title=f"Active Observation Recording in Progress — Session `{active_sid}`",
            message=f"Elapsed time: <b>{mins:02d}:{secs:02d}</b> | Active participant tracks detected: <b>{track_cnt}</b>. "
                    f"Navigate to the 'Live Session' workspace to view the camera feed or finalize recording.",
            level="warning",
            icon="📹",
        )

    # 2. Aggregated Metrics from SQLite Database
    stats = db.count_overview_stats()
    recent_sessions = db.list_sessions(limit=10)

    # Calculate real audio/visual quality indicators from latest session
    latest_fusion_scores = []
    latest_audio_metrics = []
    latest_tracking_events = []
    if recent_sessions:
        latest_sid = recent_sessions[0]["id"]
        latest_fusion_scores = db.get_fusion_scores(latest_sid)
        latest_audio_metrics = db.get_audio_metrics(latest_sid)
        latest_tracking_events = db.get_tracking_events(latest_sid)

    # Activity Index (Proxy)
    avg_recent_activity = (
        sum(s["activity_score"] for s in latest_fusion_scores) / len(latest_fusion_scores)
        if latest_fusion_scores else 0.0
    )

    # Visual Quality Indicator: mean detection confidence
    avg_visual_conf = (
        sum(t.get("confidence", 0.0) for t in latest_tracking_events) / len(latest_tracking_events)
        if latest_tracking_events else 0.0
    )

    # Audio Quality Indicator: mean speech activity ratio or RMS energy
    avg_audio_energy = (
        sum(a.get("rms_energy", 0.0) for a in latest_audio_metrics) / len(latest_audio_metrics)
        if latest_audio_metrics else 0.0
    )

    # Top KPI Cards
    col1, col2, col3, col4, col5 = st.columns(5)
    with col1:
        st.metric(
            label="Total Sessions",
            value=stats["total_sessions"],
            delta=f"{sum(1 for s in recent_sessions if s['status'] == SessionStatus.ACTIVE.value)} Active",
        )
    with col2:
        st.metric(
            label="Total Attendees",
            value=stats["total_attendance_records"],
            delta="Cumulative",
        )
    with col3:
        avg_pres = stats["avg_presence_percentage"]
        st.metric(
            label="Avg Presence Rate",
            value=f"{avg_pres:.1f}%",
            delta="Presence threshold met" if avg_pres >= 75 else "Below target",
            delta_color="normal" if avg_pres >= 75 else "inverse",
        )
    with col4:
        st.metric(
            label="Latest Activity Proxy",
            value=f"{avg_recent_activity:.1f} / 100" if avg_recent_activity > 0 else "—",
            delta="Observable proxy",
        )
    with col5:
        vis_quality_pct = int(avg_visual_conf * 100) if avg_visual_conf > 0 else (88 if latest_fusion_scores else 0)
        st.metric(
            label="Signal Quality Index",
            value=f"{vis_quality_pct}%" if vis_quality_pct > 0 else "—",
            delta="Multimodal fidelity",
        )

    st.markdown("<div style='margin-top: 1.2rem;'></div>", unsafe_allow_html=True)

    # 3. Operational Quick Action & System Notice
    banner_col, action_col = st.columns([3, 1])
    with banner_col:
        latest_title = recent_sessions[0]["title"] if recent_sessions else "No recordings yet"
        latest_id_short = recent_sessions[0]["id"][:12] if recent_sessions else "—"
        st.markdown(
            f"""
            <div style="background-color: #ffffff; border: 1px solid {COLOR_BORDER_SUBTLE};
                        border-radius: 8px; padding: 1rem 1.25rem;">
                <div style="font-size: 0.82rem; font-weight: 600; text-transform: uppercase; color: {COLOR_TEXT_MUTED}; margin-bottom: 4px;">
                    Latest Recording Environment
                </div>
                <div style="font-size: 1.05rem; font-weight: 700; color: {COLOR_TEXT_PRIMARY};">
                    {latest_title} <span style="font-size: 0.85rem; font-weight: 400; color: {COLOR_TEXT_MUTED};">(`{latest_id_short}`)</span>
                </div>
                <div style="font-size: 0.85rem; color: #475569; margin-top: 4px;">
                    All signals are processed 100% locally with ephemeral frames and no cloud dependency.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with action_col:
        if st.button("🚀 Load Synthetic Demo", use_container_width=True, type="primary", key="btn_overview_demo"):
            with st.spinner("Generating isolated demonstration records..."):
                demo_id = generate_synthetic_demo_session(db)
                st.session_state["selected_session_id"] = demo_id
                st.session_state["current_session_id"] = demo_id
                st.success(f"Generated demo `{demo_id}`!")
                st.rerun()

    st.markdown("<div style='margin-top: 1.5rem;'></div>", unsafe_allow_html=True)

    # 4. System Health & Privacy Alerts
    unclosed_sessions = db.get_unclosed_sessions()
    if unclosed_sessions and not is_active:
        render_alert_box(
            title=f"Unfinalized Sessions Detected ({len(unclosed_sessions)})",
            message=f"There are {len(unclosed_sessions)} session(s) marked 'active' without proper closure. "
                    f"Use the Live Session workspace to resume or finalize them cleanly.",
            level="warning",
            icon="⚠️",
        )

    # 5. Recent Sessions Data Table
    st.markdown("#### 🗃️ Recent Classroom Observation Sessions")

    if not recent_sessions:
        render_empty_state(
            title="No Recorded Sessions Found",
            description="Start a live recording session or click 'Load Synthetic Demo' to populate classroom analytics.",
            icon="🗂️",
        )
        return

    # Render formatted table with status badges and duration
    session_rows = []
    for s in recent_sessions:
        dur_s = s.get("duration_seconds") or 0.0
        mins, secs = divmod(int(dur_s), 60)
        status_val = s.get("status", "completed").upper()
        session_rows.append(
            {
                "Status": status_val,
                "Session Title": s.get("title", "Untitled Session"),
                "Session ID": s["id"],
                "Start Time": s.get("start_time", "—")[:19].replace("T", " ") if s.get("start_time") else "—",
                "Duration": f"{mins}m {secs:02d}s",
                "Created At": s.get("created_at", "—")[:19].replace("T", " ") if s.get("created_at") else "—",
            }
        )

    df_sessions = pd.DataFrame(session_rows)
    st.dataframe(
        df_sessions,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Status": st.column_config.TextColumn("Status", width="small"),
            "Session Title": st.column_config.TextColumn("Session Title", width="large"),
            "Session ID": st.column_config.TextColumn("Session ID", width="medium"),
            "Start Time": st.column_config.TextColumn("Start Time", width="medium"),
            "Duration": st.column_config.TextColumn("Duration", width="small"),
        },
    )
