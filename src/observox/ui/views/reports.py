"""Workspace 6: Session Analytical Reports & Export View Controller."""

from __future__ import annotations

import io
import json
from typing import Any, Dict, List, Optional
import pandas as pd
import streamlit as st

from observox.analytics.session_analytics import generate_session_summary
from observox.config.settings import AppConfig, get_config
from observox.core.schemas.attendance import AttendanceStatus
from observox.database.repository import DatabaseManager
from observox.services.export_service import ExportService
from observox.ui.components.charts import (
    build_activity_timeline_chart,
    build_attendance_distribution_chart,
)
from observox.ui.components.selectors import session_selector
from observox.ui.styles.design_system import (
    COLOR_BORDER_SUBTLE,
    COLOR_PRIMARY,
    COLOR_TEXT_MUTED,
    COLOR_TEXT_PRIMARY,
    render_alert_box,
    render_empty_state,
    render_section_heading,
    render_status_badge,
)


def render_session_reports(db: DatabaseManager, config: Optional[AppConfig] = None) -> None:
    """Render comprehensive session analytical summary and multi-format exports."""
    cfg = config or get_config()

    render_section_heading(
        title="Session Analytical Reports & Exports",
        subtitle="Consolidated executive reports integrating presence verification, multimodal activity profiles, and pedagogical records.",
        badge_text="Executive Summary",
        badge_status="neutral",
    )

    sid = session_selector(db, label="Choose Session to Generate Report:", key="sel_sess_reports")
    if not sid:
        return

    summary = generate_session_summary(db, sid)
    if "error" in summary:
        render_alert_box(
            title="Unable to Generate Report",
            message=summary["error"],
            level="warning",
            icon="⚠️",
        )
        return

    duration_s = summary.get("duration_seconds", 0.0) or 0.0
    mins, secs = divmod(int(duration_s), 60)
    att = summary.get("attendance", {})
    act = summary.get("activity", {})
    recs = summary.get("recommendations", {})

    # 1. Executive Report Card Header
    status_label = summary.get("status", "completed").upper()
    status_kind = "success" if status_label == "COMPLETED" else "neutral"

    st.markdown(
        f"""
        <div style="background-color: #ffffff; border: 1px solid {COLOR_BORDER_SUBTLE};
                    border-radius: 8px; padding: 1.25rem; margin-bottom: 1.2rem;">
            <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px;">
                <div>
                    <div style="font-size: 0.8rem; font-weight: 600; text-transform: uppercase; color: {COLOR_TEXT_MUTED};">
                        Executive Observation Report
                    </div>
                    <div style="font-size: 1.35rem; font-weight: 700; color: {COLOR_TEXT_PRIMARY};">
                        {summary.get('title', 'Classroom Observation')}
                    </div>
                    <div style="font-size: 0.85rem; color: #475569; margin-top: 2px;">
                        Session ID: <code>{sid}</code> | Created: {summary.get('created_at', '—')[:19].replace('T', ' ')}
                    </div>
                </div>
                <div style="display: flex; gap: 8px; align-items: center;">
                    {render_status_badge(status_label, status_kind)}
                    <span style="background-color: #f1f5f9; color: #334155; font-size: 0.8rem; font-weight: 600;
                                 padding: 4px 10px; border-radius: 6px; font-variant-numeric: tabular-nums;">
                        Duration: {mins}m {secs:02d}s
                    </span>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # 2. Executive KPI Summary Cards
    r1, r2, r3, r4 = st.columns(4)
    with r1:
        st.metric(label="Total Tracked", value=att.get("total_participants", 0))
    with r2:
        present_cnt = att.get("present", 0)
        pres_pct = att.get("average_presence_percentage", 0.0)
        st.metric(label="Present Students", value=present_cnt, delta=f"{pres_pct:.1f}% Avg Presence")
    with r3:
        mean_act = act.get("mean_activity_score", 0.0)
        st.metric(label="Mean Activity Index", value=f"{mean_act:.1f} / 100", delta="Observable proxy")
    with r4:
        st.metric(label="Pedagogical Suggestions", value=recs.get("total", 0), delta="Evidence-backed")

    st.markdown("<div style='margin-top: 1.2rem;'></div>", unsafe_allow_html=True)

    # 3. Visual Charts Overview: Donut Chart + Timeline
    c_chart1, c_chart2 = st.columns([1, 2])

    with c_chart1:
        insufficient_cnt = att.get("insufficient_presence", 0)
        pending_cnt = att.get("pending_confirmation", 0)
        fig_donut = build_attendance_distribution_chart(present_cnt, insufficient_cnt, pending_cnt)
        st.plotly_chart(fig_donut, use_container_width=True)

    with c_chart2:
        timeline_items = act.get("timeline", [])
        if timeline_items:
            times = [t["window_end"] for t in timeline_items]
            scores = [t["activity_score"] for t in timeline_items]
            fig_time = build_activity_timeline_chart(times, scores)
            st.plotly_chart(fig_time, use_container_width=True)
        else:
            st.info("No activity timeline recorded for this session.")

    st.markdown("<div style='margin-top: 1rem;'></div>", unsafe_allow_html=True)

    # 4. Tabular Breakdown Subsections
    rep_tabs = st.tabs(["📋 Attendance Ledger", "📈 Activity Profile", "💡 Teaching Suggestions Record"])

    with rep_tabs[0]:
        att_records = att.get("records", [])
        if att_records:
            df_att = pd.DataFrame(
                [
                    {
                        "Track ID": f"#P_{r['track_id']}",
                        "Roster Name": r.get("roster_name") or "— (Unmapped)",
                        "Student ID": r.get("student_id") or "—",
                        "Status": str(r["status"]).replace("_", " ").title(),
                        "Presence Duration": f"{r['presence_duration_seconds']:.1f}s",
                        "Presence %": f"{r['presence_percentage']:.1f}%",
                    }
                    for r in att_records
                ]
            )
            st.dataframe(df_att, use_container_width=True, hide_index=True)
        else:
            st.info("No attendance records recorded for this session.")

    with rep_tabs[1]:
        if timeline_items:
            df_act = pd.DataFrame(
                [
                    {
                        "Window End": f"{f['window_end']:.1f}s",
                        "Visual Presence": f"{f.get('visual_presence', 0.0) * 100:.1f}%",
                        "Audio Activity": f"{f.get('audio_activity', 0.0) * 100:.1f}%",
                        "Activity Score": f"{f['activity_score']:.1f}",
                        "Pattern Label": f.get("label", "Discussion"),
                    }
                    for f in timeline_items
                ]
            )
            st.dataframe(df_act, use_container_width=True, hide_index=True)
        else:
            st.info("No timeline records found.")

    with rep_tabs[2]:
        rec_items = recs.get("items", [])
        if rec_items:
            df_recs = pd.DataFrame(
                [
                    {
                        "Timestamp": f"{r['timestamp']:.1f}s" if isinstance(r.get("timestamp"), (int, float)) else str(r.get("timestamp")),
                        "Priority": r.get("priority", "Medium"),
                        "Condition": r["condition"],
                        "Observation": r.get("explanation", ""),
                        "Suggested Action": r["suggestion"],
                    }
                    for r in rec_items
                ]
            )
            st.dataframe(df_recs, use_container_width=True, hide_index=True)
        else:
            st.info("No pedagogical recommendations triggered.")

    st.markdown("<div style='margin-top: 1.5rem;'></div>", unsafe_allow_html=True)

    # 5. Export Actions Deck
    st.markdown("#### 📥 Export Data & Executive Reports")
    export_service = ExportService(db)
    full_csv = export_service.generate_full_session_csv(sid)

    col_e1, col_e2, col_e3 = st.columns(3)
    with col_e1:
        st.download_button(
            label="📊 Multi-Section Report (CSV)",
            data=full_csv,
            file_name=f"observox_full_report_{sid}.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with col_e2:
        csv_att_buf = io.StringIO()
        if att.get("records"):
            pd.DataFrame(att["records"]).to_csv(csv_att_buf, index=False)
        st.download_button(
            label="📋 Attendance Ledger Only (CSV)",
            data=csv_att_buf.getvalue(),
            file_name=f"attendance_ledger_{sid}.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with col_e3:
        summary_json = json.dumps(summary, indent=2, default=str)
        st.download_button(
            label="📑 Executive Summary (JSON)",
            data=summary_json,
            file_name=f"summary_{sid}.json",
            mime="application/json",
            use_container_width=True,
        )
