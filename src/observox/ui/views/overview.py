"""Workspace 1: Overview Dashboard View Controller."""

from __future__ import annotations

from contextlib import suppress
import shutil
import time
from typing import Optional
import pandas as pd
import streamlit as st

from observox.analytics.reporting import generate_synthetic_demo_session
from observox.analytics.session_analytics import generate_session_summary
from observox.config.settings import AppConfig, get_config
from observox.core.schemas.session import SessionStatus
from observox.database.repository import DatabaseManager
from observox.ui.components.charts import build_longitudinal_trend_chart
from observox.ui.styles.design_system import (
    get_theme_tokens,
    render_alert_box,
    render_empty_state,
    render_section_heading,
    render_status_badge,
)


def render_dashboard_overview(db: DatabaseManager, config: Optional[AppConfig] = None) -> None:
    """Render top-level executive metrics, system readiness, attendance trends, and recent sessions."""
    cfg = config or get_config()
    t = get_theme_tokens()

    render_section_heading(
        title="Overview Dashboard",
        subtitle="Executive classroom telemetry, attendance confirmation status, system readiness, and privacy posture.",
        badge_text="Demo Mode" if cfg.demo_mode else "Local-First",
        badge_status="warning" if cfg.demo_mode else "success",
    )

    # 1. Active Session Alert Banner
    is_active = st.session_state.get("session_active", False)
    active_sid = st.session_state.get("current_session_id")
    if is_active and active_sid:
        elapsed = int(
            time.time()
            - (st.session_state.get("session_start_time") or time.time())
            + st.session_state.get("session_accumulated_seconds", 0.0)
        )
        mins, secs = divmod(elapsed, 60)
        track_cnt = len(st.session_state.get("live_track_events", {}))
        render_alert_box(
            title=f"Active Observation Session in Progress — {active_sid}",
            message=f"Elapsed time: <b>{mins:02d}:{secs:02d}</b> | Active anonymous tracks: <b>{track_cnt}</b>. "
            f"Use <b>Session Studio</b> in the sidebar to manage or finalize the session.",
            level="warning",
            icon="📹",
        )

    # 2. Scope filter: All vs Private Local vs Synthetic Demo
    scope_col1, scope_col2 = st.columns([2, 3])
    with scope_col1:
        scope_filter = st.selectbox(
            "Dataset View Scope",
            options=["all", "local", "demo"],
            format_func=lambda v: {
                "all": "All Sessions (Local + Synthetic Demo)",
                "local": "Local Classroom Sessions Only",
                "demo": "Synthetic Demo Sessions Only",
            }[v],
            key="overview_scope_filter",
        )
    with scope_col2:
        # Privacy & Epistemic Notice strip
        st.caption(
            "Privacy Status: Anonymous ephemeral spatial tracking only • Zero cloud offloading • "
            "No biometric recognition or psychological claims."
        )

    is_demo_arg = None if scope_filter == "all" else (scope_filter == "demo")
    stats = db.count_overview_stats()
    recent_sessions = db.list_sessions(limit=25, is_demo=is_demo_arg)

    # Compute genuine activity & confidence metrics from latest session in scope
    latest_fusion_scores = []
    if recent_sessions:
        latest_fusion_scores = db.get_fusion_scores(recent_sessions[0]["id"])

    avg_recent_activity = (
        sum(float(s["activity_score"]) for s in latest_fusion_scores) / len(latest_fusion_scores)
        if latest_fusion_scores
        else None
    )
    avg_signal_conf = (
        sum(float(s.get("confidence", 0.0)) for s in latest_fusion_scores) / len(latest_fusion_scores)
        if latest_fusion_scores
        else None
    )

    active_count = sum(
        1
        for s in recent_sessions
        if s.get("status") in (SessionStatus.ACTIVE.value, SessionStatus.PAUSED.value)
    )

    # 3. Top Executive KPIs
    col1, col2, col3, col4, col5 = st.columns(5)
    with col1:
        st.metric(
            label="Total Sessions",
            value=len(recent_sessions) if scope_filter != "all" else stats["total_sessions"],
            delta=f"{stats.get('private_sessions', 0)} Local / {stats.get('demo_sessions', 0)} Demo",
        )
    with col2:
        confirmed_cnt = stats.get("confirmed_attendance_records", 0)
        total_rec = stats.get("total_attendance_records", 0)
        st.metric(
            label="Confirmed Attendance",
            value=f"{confirmed_cnt} / {total_rec}",
            delta="Teacher-verified",
        )
    with col3:
        avg_pres = stats["avg_presence_percentage"]
        st.metric(
            label="Avg Presence Estimate",
            value=f"{avg_pres:.1f}%",
            delta="Present tracks avg" if total_rec > 0 else "No records yet",
        )
    with col4:
        st.metric(
            label="Active Sessions",
            value=active_count,
            delta="Unclosed / Live" if active_count > 0 else "All finalized",
        )
    with col5:
        st.metric(
            label="Latest Activity Proxy",
            value=f"{avg_recent_activity:.1f} / 100" if avg_recent_activity is not None else "—",
            delta=f"Conf: {int(avg_signal_conf * 100)}%" if avg_signal_conf is not None else "No fusion data",
        )

    st.markdown("<div style='margin-top: 1rem;'></div>", unsafe_allow_html=True)

    # 4. System Readiness Strip + Quick Actions
    readiness_col, actions_col = st.columns([3, 2])
    with readiness_col:
        try:
            db_latency = db.ping()
            db_ok = True
        except Exception:
            db_latency = -1.0
            db_ok = False
        model_ok = cfg.storage.face_model_path.exists()
        ffmpeg_ok = shutil.which("ffmpeg") is not None

        db_badge = render_status_badge(
            f"DB OK ({db_latency:.1f} ms)" if db_ok else "DB ERROR", "success" if db_ok else "danger"
        )
        model_badge = render_status_badge(
            "MediaPipe Ready" if model_ok else "Model Missing", "success" if model_ok else "danger"
        )
        ff_badge = render_status_badge(
            "FFmpeg Ready" if ffmpeg_ok else "FFmpeg Optional", "success" if ffmpeg_ok else "neutral"
        )
        priv_badge = render_status_badge("No Biometrics Stored", "info")

        st.markdown(
            f"""
            <div style="background-color: {t["bg_card"]}; border: 1px solid {t["border_subtle"]};
                        border-radius: 8px; padding: 0.9rem 1.15rem;">
                <div style="font-size: 0.76rem; font-weight: 600; text-transform: uppercase;
                            color: {t["text_muted"]}; margin-bottom: 0.5rem;">
                    System Readiness &amp; Privacy Status
                </div>
                <div style="display: flex; flex-wrap: wrap; gap: 8px;">
                    {db_badge} {model_badge} {ff_badge} {priv_badge}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with actions_col:
        qa1, qa2 = st.columns(2)
        with qa1:
            if st.button(
                "🚀 Run Demo Session", use_container_width=True, type="primary", key="btn_overview_demo"
            ):
                with st.spinner("Creating synthetic demo session..."):
                    demo_id = generate_synthetic_demo_session(db)
                    st.session_state["selected_session_id"] = demo_id
                    st.session_state["current_session_id"] = demo_id
                    st.success(f"Demo created: `{demo_id}`")
                    st.rerun()
        with qa2:
            if st.button("📹 Open Session Studio", use_container_width=True, key="btn_overview_studio"):
                st.session_state["active_nav"] = "session-studio"
                with suppress(Exception):
                    st.query_params["page"] = "session-studio"
                st.rerun()

    st.markdown("<div style='margin-top: 1.2rem;'></div>", unsafe_allow_html=True)

    # 5. Cross-Session Attendance & Activity Trend + Recent Sessions Table
    if not recent_sessions:
        render_empty_state(
            title="No Observation Sessions in Current Filter",
            description="Launch a recording in Session Studio or click 'Run Demo Session' to generate synthetic classroom telemetry.",
            icon="🗂️",
        )
        return

    chart_sessions = list(reversed(recent_sessions[:10]))
    labels = []
    pres_vals = []
    act_vals = []
    for s in chart_sessions:
        sum_s = generate_session_summary(db, s["id"])
        labels.append(f"{s['title'][:18]} ({s['id'][-6:]})")
        pres_vals.append(float(sum_s.get("attendance", {}).get("average_presence_percentage", 0.0)))
        act_vals.append(float(sum_s.get("activity", {}).get("mean_activity_score", 0.0)))

    st.plotly_chart(
        build_longitudinal_trend_chart(labels, pres_vals, act_vals),
        use_container_width=True,
    )

    unclosed_sessions = db.get_unclosed_sessions()
    if unclosed_sessions and not is_active:
        render_alert_box(
            title=f"Unfinalized Sessions Detected ({len(unclosed_sessions)})",
            message=f"There are {len(unclosed_sessions)} session(s) left in 'active' or 'paused' state. "
            f"Inspect or close them in Session History or Session Studio.",
            level="warning",
            icon="⚠️",
        )

    st.markdown("#### 🗃️ Recent Classroom Sessions")
    rows = []
    for s in recent_sessions[:12]:
        dur_s = float(s.get("duration_seconds") or 0.0)
        mins, secs = divmod(int(dur_s), 60)
        rows.append(
            {
                "Origin": "SYNTHETIC DEMO" if s.get("is_demo") else "LOCAL",
                "Status": str(s.get("status", "completed")).upper(),
                "Title": s.get("title", "Untitled"),
                "Subject": s.get("subject", "General"),
                "Type": str(s.get("session_type", "lecture")).replace("_", " ").title(),
                "Duration": f"{mins}m {secs:02d}s",
                "Session ID": s["id"],
            }
        )
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
