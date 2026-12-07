"""Workspace 7: Reports & Multi-Format Exports View Controller."""

from __future__ import annotations

import io
import json
from typing import Optional
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from observox.analytics.session_analytics import generate_session_summary
from observox.config.settings import AppConfig, get_config
from observox.database.repository import DatabaseManager
from observox.services.export_service import ExportService
from observox.ui.components.charts import (
    build_activity_timeline_chart,
    build_attendance_distribution_chart,
)
from observox.ui.components.selectors import session_selector
from observox.ui.styles.design_system import (
    get_theme_tokens,
    render_alert_box,
    render_section_heading,
    render_status_badge,
)


def render_session_reports(db: DatabaseManager, config: Optional[AppConfig] = None) -> None:
    """Render reproducible session reports, printable HTML preview, and CSV/JSON exports."""
    _ = config or get_config()
    t = get_theme_tokens()

    render_section_heading(
        title="Reports & Exports",
        subtitle="Reproducible session summaries built directly from persisted SQLite computations with CSV, JSON, and Printable HTML exports.",
        badge_text="Timestamped Exports",
        badge_status="neutral",
    )

    sid = session_selector(db, label="Select Session to Generate Report:", key="sel_sess_reports")
    if not sid:
        return

    summary = generate_session_summary(db, sid)
    if "error" in summary:
        render_alert_box("Unable to Generate Report", str(summary["error"]), level="warning", icon="⚠️")
        return

    duration_s = float(summary.get("duration_seconds") or 0.0)
    mins, secs = divmod(int(duration_s), 60)
    att = summary.get("attendance", {})
    act = summary.get("activity", {})
    recs = summary.get("recommendations", {})
    gen_ts = str(summary.get("report_generated_at", ""))[:19].replace("T", " ")

    # 1. Executive Header Card
    status_label = str(summary.get("status", "completed")).upper()
    origin_badge = render_status_badge(
        "SYNTHETIC DEMO" if summary.get("is_demo") else "LOCAL CLASSROOM",
        "warning" if summary.get("is_demo") else "info",
    )
    status_badge = render_status_badge(status_label, "success" if status_label == "COMPLETED" else "neutral")

    st.markdown(
        f"""
        <div style="background-color: {t["bg_card"]}; border: 1px solid {t["border_subtle"]};
                    border-radius: 8px; padding: 1.15rem 1.25rem; margin-bottom: 1rem;">
            <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px;">
                <div>
                    <div style="font-size: 0.76rem; font-weight: 600; text-transform: uppercase; color: {t["text_muted"]};">
                        Observation Summary Report • Generated {gen_ts} UTC
                    </div>
                    <div style="font-size: 1.3rem; font-weight: 700; color: {t["text_primary"]};">
                        {summary.get("title", "Session")}
                    </div>
                    <div style="font-size: 0.84rem; color: {t["text_muted"]}; margin-top: 2px;">
                        Session ID: <code>{sid}</code> | Subject: <strong>{summary.get("subject", "General")}</strong> | Duration: <strong>{mins}m {secs:02d}s</strong>
                    </div>
                </div>
                <div style="display: flex; gap: 6px; align-items: center;">
                    {origin_badge} {status_badge}
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # 2. Summary KPIs
    r1, r2, r3, r4 = st.columns(4)
    with r1:
        st.metric("Observed Tracks", att.get("total_participants", 0))
    with r2:
        st.metric(
            "Present Estimate",
            att.get("present", 0),
            f"{att.get('confirmed', 0)} Confirmed • {att.get('average_presence_percentage', 0.0):.0f}% Avg",
        )
    with r3:
        st.metric("Mean Activity Proxy", f"{act.get('mean_activity_score', 0.0):.1f} / 100")
    with r4:
        st.metric("Suggestions Logged", recs.get("total", 0))

    # 3. Charts
    c_chart1, c_chart2 = st.columns([1, 2])
    with c_chart1:
        fig_donut = build_attendance_distribution_chart(
            int(att.get("present", 0)),
            int(att.get("insufficient", 0)),
            int(att.get("pending", 0)),
        )
        st.plotly_chart(fig_donut, use_container_width=True)
    with c_chart2:
        timeline_items = act.get("timeline", [])
        if timeline_items:
            st.plotly_chart(
                build_activity_timeline_chart(
                    [t_item["window_end"] for t_item in timeline_items],
                    [t_item["activity_score"] for t_item in timeline_items],
                ),
                use_container_width=True,
            )
        else:
            st.info("No activity timeline windows recorded for this session.")

    # 4. Data Subtabs + Printable HTML Report Preview
    rep_tabs = st.tabs(
        [
            "📋 Attendance Summary",
            "📈 Timeline Data",
            "💡 Advice Log",
            "🖨️ Printable Report Preview (HTML/PDF)",
        ]
    )
    export_service = ExportService(db)
    html_report = export_service.generate_html_report(sid)

    with rep_tabs[0]:
        if att.get("records"):
            df_att = pd.DataFrame(
                [
                    {
                        "Track ID": f"#P_{r['track_id']}",
                        "Roster Name": r.get("roster_name") or "— (Unmapped)",
                        "Student ID": r.get("student_id") or "—",
                        "Status": str(r["status"]),
                        "Teacher Confirmed": "Yes" if r.get("is_confirmed") else "Pending",
                        "Presence %": f"{r['presence_percentage']:.1f}%",
                    }
                    for r in att["records"]
                ]
            )
            st.dataframe(df_att, use_container_width=True, hide_index=True)
        else:
            st.info("No attendance records recorded.")

    with rep_tabs[1]:
        if timeline_items:
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "Window End": f"{f['window_end']:.1f}s",
                            "Visual Presence": f"{float(f.get('visual_presence', 0.0)) * 100:.1f}%",
                            "Audio Activity": f"{float(f.get('audio_activity', 0.0)) * 100:.1f}%",
                            "Activity Score": f"{float(f['activity_score']):.1f}",
                            "Label": f.get("label", ""),
                        }
                        for f in timeline_items
                    ]
                ),
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("No timeline records found.")

    with rep_tabs[2]:
        if recs.get("items"):
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "Time": f"{r['timestamp']:.1f}s"
                            if isinstance(r.get("timestamp"), (int, float))
                            else str(r.get("timestamp")),
                            "Priority": r.get("priority", "Medium"),
                            "Condition": r["condition"],
                            "Suggested Action": r["suggestion"],
                        }
                        for r in recs["items"]
                    ]
                ),
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("No recommendations logged.")

    with rep_tabs[3]:
        st.caption(
            "Use the Download HTML button below and open in any browser (Ctrl+P -> Save as PDF) to generate a formatted PDF handout."
        )
        components.html(html_report, height=480, scrolling=True)

    # 5. Export Buttons
    st.markdown("#### 📥 Download Timestamped Reports")
    full_csv = export_service.generate_full_session_csv(sid)
    summary_json = json.dumps(summary, indent=2, default=str)

    e1, e2, e3, e4 = st.columns(4)
    with e1:
        st.download_button(
            "📊 Full Report (CSV)",
            data=full_csv,
            file_name=f"observox_full_{sid}.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with e2:
        csv_att_buf = io.StringIO()
        if att.get("records"):
            pd.DataFrame(att["records"]).to_csv(csv_att_buf, index=False)
        st.download_button(
            "📋 Attendance Only (CSV)",
            data=csv_att_buf.getvalue(),
            file_name=f"attendance_{sid}.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with e3:
        st.download_button(
            "📑 Structured Data (JSON)",
            data=summary_json,
            file_name=f"summary_{sid}.json",
            mime="application/json",
            use_container_width=True,
        )
    with e4:
        st.download_button(
            "🖨️ Printable HTML (for PDF)",
            data=html_report,
            file_name=f"report_{sid}.html",
            mime="text/html",
            use_container_width=True,
        )
