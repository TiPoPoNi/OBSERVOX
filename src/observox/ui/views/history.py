"""Workspace 6: Session History, Longitudinal Trends & Two-Session Comparison."""

from __future__ import annotations

import json
from typing import Optional
import pandas as pd
import streamlit as st

from observox.analytics.longitudinal import compare_sessions, compute_weekly_summary
from observox.analytics.session_analytics import generate_session_summary
from observox.config.settings import AppConfig, get_config
from observox.database.repository import DatabaseManager
from observox.services.export_service import ExportService
from observox.ui.components.charts import build_longitudinal_trend_chart
from observox.ui.styles.design_system import (
    render_alert_box,
    render_empty_state,
    render_section_heading,
)


def render_history_section(db: DatabaseManager, config: Optional[AppConfig] = None) -> None:
    """Render historical sessions, filters, cross-session comparison, drill-down, and safe deletion."""
    _ = config or get_config()

    render_section_heading(
        title="Session History & Comparisons",
        subtitle="Filter historical sessions, analyze weekly aggregate trends, compare sessions safely, and inspect drill-downs.",
        badge_text="Longitudinal Analysis",
        badge_status="neutral",
    )

    all_sessions = db.list_sessions(limit=200)
    if not all_sessions:
        render_empty_state(
            title="No Historical Sessions Recorded",
            description="Complete a session in Session Studio or generate a synthetic demo to view historical trends.",
            icon="🗂️",
        )
        return

    # 1. Filters: Origin (Local vs Demo), Subject, Type, Text Search
    subjects = ["All"] + sorted({str(s.get("subject", "General")) for s in all_sessions})
    types = ["All"] + sorted({str(s.get("session_type", "lecture")) for s in all_sessions})

    f1, f2, f3, f4 = st.columns(4)
    with f1:
        origin_filt = st.selectbox("Origin Scope", ["All", "Local Only", "Synthetic Demo"], key="hist_origin")
    with f2:
        subj_filt = st.selectbox("Subject", subjects, key="hist_subj")
    with f3:
        type_filt = st.selectbox("Session Type", types, key="hist_type")
    with f4:
        text_filt = (
            st.text_input("Search Title / ID", placeholder="Keyword...", key="hist_search").strip().lower()
        )

    filtered = []
    for s in all_sessions:
        if origin_filt == "Local Only" and s.get("is_demo"):
            continue
        if origin_filt == "Synthetic Demo" and not s.get("is_demo"):
            continue
        if subj_filt != "All" and s.get("subject", "General") != subj_filt:
            continue
        if type_filt != "All" and s.get("session_type", "lecture") != type_filt:
            continue
        if text_filt and text_filt not in f"{s.get('title', '')} {s['id']}".lower():
            continue
        filtered.append(s)

    if not filtered:
        st.warning("No sessions match the selected filters.")
        return

    summaries = [generate_session_summary(db, s["id"]) for s in filtered]

    # 2. Aggregate Trend Chart & Weekly Summary
    ordered = list(reversed(summaries[:15]))
    st.plotly_chart(
        build_longitudinal_trend_chart(
            session_labels=[f"{x['title'][:16]} ({x['session_id'][-6:]})" for x in ordered],
            presence_rates=[float(x["attendance"]["average_presence_percentage"]) for x in ordered],
            activity_scores=[float(x["activity"]["mean_activity_score"]) for x in ordered],
        ),
        use_container_width=True,
    )

    weekly = compute_weekly_summary(summaries)
    if weekly:
        st.markdown("##### Weekly Longitudinal Aggregates")
        st.dataframe(pd.DataFrame(weekly), use_container_width=True, hide_index=True)

    # 3. Master Session Table
    st.markdown("##### Filtered Session Directory")
    dir_rows = []
    for s, sum_s in zip(filtered, summaries):
        dur_s = float(s.get("duration_seconds") or 0.0)
        dir_rows.append(
            {
                "Session ID": s["id"],
                "Origin": "DEMO" if s.get("is_demo") else "LOCAL",
                "Title": s["title"],
                "Subject": s.get("subject", "General"),
                "Type": str(s.get("session_type", "lecture")).replace("_", " ").title(),
                "Status": str(s.get("status", "")).upper(),
                "Attendees": sum_s["attendance"]["total_participants"],
                "Presence %": f"{sum_s['attendance']['average_presence_percentage']:.1f}%",
                "Activity": f"{sum_s['activity']['mean_activity_score']:.1f}",
                "Duration": f"{int(dur_s // 60)}m {int(dur_s % 60):02d}s",
            }
        )
    st.dataframe(pd.DataFrame(dir_rows), use_container_width=True, hide_index=True)

    st.markdown("<div style='margin-top: 1.2rem;'></div>", unsafe_allow_html=True)

    # 4. Two-Session Comparison + Drill-down & Safe Deletion Tabs
    tab_comp, tab_drill = st.tabs(["⚖️ Compare Two Sessions", "🔍 Session Drill-Down & Deletion"])

    sess_ids = [s["id"] for s in filtered]
    id_to_label = {s["id"]: f"{s['title']} ({s['id'][-10:]})" for s in filtered}

    with tab_comp:
        if len(sess_ids) < 2:
            st.info("Need at least two sessions in the filtered list to compare.")
        else:
            cc1, cc2 = st.columns(2)
            with cc1:
                sa = st.selectbox(
                    "Baseline Session (A)",
                    sess_ids,
                    index=0,
                    format_func=lambda i: id_to_label[i],
                    key="comp_a",
                )
            with cc2:
                sb = st.selectbox(
                    "Target Session (B)",
                    sess_ids,
                    index=min(1, len(sess_ids) - 1),
                    format_func=lambda i: id_to_label[i],
                    key="comp_b",
                )

            sum_a = generate_session_summary(db, sa)
            sum_b = generate_session_summary(db, sb)
            comp = compare_sessions(sum_a, sum_b)

            if not comp["is_compatible"] and comp.get("compatibility_warning"):
                render_alert_box(
                    title="Incompatible Session Comparison Warning",
                    message=comp["compatibility_warning"],
                    level="warning",
                    icon="⚠️",
                )

            m = comp["metrics"]
            cm1, cm2, cm3, cm4 = st.columns(4)
            with cm1:
                st.metric(
                    "Activity Proxy (B)",
                    f"{m['mean_activity_score']['target']:.1f}",
                    f"{m['mean_activity_score']['delta']:+.1f} vs A",
                )
            with cm2:
                st.metric(
                    "Presence % (B)",
                    f"{m['average_presence_percentage']['target']:.1f}%",
                    f"{m['average_presence_percentage']['delta']:+.1f}%",
                )
            with cm3:
                st.metric(
                    "Duration (min)",
                    f"{m['duration_minutes']['target']:.1f}m",
                    f"{m['duration_minutes']['delta']:+.1f}m",
                )
            with cm4:
                st.metric(
                    "Recommendations",
                    m["recommendations_count"]["target"],
                    f"{m['recommendations_count']['delta']:+d}",
                )

    with tab_drill:
        sel_drill = st.selectbox(
            "Select Session to Inspect or Delete",
            sess_ids,
            format_func=lambda i: id_to_label[i],
            key="drill_sel",
        )
        drill_sum = generate_session_summary(db, sel_drill)

        d1, d2, d3 = st.columns(3)
        with d1:
            export_svc = ExportService(db)
            st.download_button(
                "📥 Download CSV Report",
                data=export_svc.generate_full_session_csv(sel_drill),
                file_name=f"observox_{sel_drill}.csv",
                mime="text/csv",
                use_container_width=True,
            )
        with d2:
            st.download_button(
                "📥 Download Summary JSON",
                data=json.dumps(drill_sum, indent=2, default=str),
                file_name=f"observox_{sel_drill}.json",
                mime="application/json",
                use_container_width=True,
            )
        with d3:
            with st.popover("🗑️ Delete Session", use_container_width=True):
                st.warning(
                    f"Permanently delete session `{sel_drill}` and all attendance, fusion, and recommendation records."
                )
                confirm_del = st.checkbox("Confirm permanent deletion", key=f"chk_del_{sel_drill}")
                if st.button(
                    "Execute Permanent Delete",
                    type="primary",
                    disabled=not confirm_del,
                    key=f"btn_del_{sel_drill}",
                ):
                    db.delete_session(sel_drill)
                    st.success(f"Deleted session `{sel_drill}`.")
                    st.rerun()
