"""Workspace 3: Presence Attendance View Controller."""

from __future__ import annotations

import io
import json
from typing import Any, Dict, List, Optional
import pandas as pd
import streamlit as st

from observox.core.schemas.attendance import AttendanceStatus
from observox.database.repository import DatabaseManager
from observox.services.session_service import SessionService
from observox.ui.components.selectors import session_selector
from observox.ui.styles.design_system import (
    COLOR_BORDER_SUBTLE,
    COLOR_PRIMARY,
    COLOR_TEXT_MUTED,
    COLOR_TEXT_PRIMARY,
    STATUS_COLORS,
    render_alert_box,
    render_empty_state,
    render_section_heading,
    render_status_badge,
)


def render_attendance_section(
    db: DatabaseManager,
    session_service: Optional[SessionService] = None,
) -> None:
    """Render presence attendance ledger, manual roster mapping, and exports."""
    sess_service = session_service or SessionService(db)

    render_section_heading(
        title="Attendance Ledger & Roster Workspace",
        subtitle="Sustained classroom presence verification, ephemeral tracking identifiers, and instructor-governed roster mapping.",
        badge_text="Audited Presence",
        badge_status="success",
    )

    sid = session_selector(db, label="Choose Session to Review Attendance:", key="sel_sess_attendance")
    if not sid:
        return

    records = db.get_attendance_records(sid)

    # 1. Attendance Executive KPIs
    total_rec = len(records)
    present_cnt = sum(1 for r in records if r["status"] == AttendanceStatus.PRESENT.value)
    insufficient_cnt = sum(1 for r in records if r["status"] == AttendanceStatus.INSUFFICIENT_PRESENCE.value)
    pending_cnt = sum(1 for r in records if r["status"] == AttendanceStatus.PENDING_CONFIRMATION.value)
    rate = (present_cnt / total_rec * 100.0) if total_rec > 0 else 0.0

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        st.metric(label="Total Tracked", value=total_rec)
    with k2:
        st.metric(
            label="Marked Present",
            value=present_cnt,
            delta=f"{rate:.1f}% Rate",
            delta_color="normal" if rate >= 75 else "inverse",
        )
    with k3:
        st.metric(label="Insufficient Presence", value=insufficient_cnt)
    with k4:
        st.metric(label="Pending Review", value=pending_cnt)

    st.markdown("<div style='margin-top: 1.2rem;'></div>", unsafe_allow_html=True)

    # 2. Main Attendance Ledger Table
    st.markdown(f"#### 📋 Attendance Ledger for Session `{sid[:12]}...`")

    if not records:
        render_empty_state(
            title="No Attendance Records Found",
            description=f"Session `{sid}` does not have recorded attendance yet. Finalize the session in the Live Session workspace to evaluate presence.",
            icon="📋",
        )
    else:
        ledger_rows = []
        for r in records:
            status_raw = r["status"]
            status_badge_text = status_raw.replace("_", " ").title()

            ledger_rows.append(
                {
                    "Track ID": f"#P_{r['track_id']}",
                    "Roster Name": r.get("roster_name") or "— (Unmapped)",
                    "Student ID": r.get("student_id") or "—",
                    "Status": status_badge_text,
                    "Presence Duration": f"{r['presence_duration_seconds']:.1f} s",
                    "Presence %": f"{r['presence_percentage']:.1f}%",
                    "Intervals": r.get("detection_intervals", 0),
                    "First Seen": f"{r['first_seen']:.1f}s" if r.get("first_seen") is not None else "—",
                    "Last Seen": f"{r['last_seen']:.1f}s" if r.get("last_seen") is not None else "—",
                    "Notes": r.get("notes") or "",
                }
            )

        df_records = pd.DataFrame(ledger_rows)
        st.dataframe(
            df_records,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Track ID": st.column_config.TextColumn("Track ID", width="small"),
                "Roster Name": st.column_config.TextColumn("Roster Name", width="medium"),
                "Student ID": st.column_config.TextColumn("Student ID", width="small"),
                "Status": st.column_config.TextColumn("Status", width="medium"),
                "Presence Duration": st.column_config.TextColumn("Presence Duration", width="small"),
                "Presence %": st.column_config.TextColumn("Presence %", width="small"),
            },
        )

        # Export Controls
        col_dl1, col_dl2 = st.columns(2)
        with col_dl1:
            csv_buffer = io.StringIO()
            df_records.to_csv(csv_buffer, index=False)
            st.download_button(
                label="📥 Download Attendance CSV",
                data=csv_buffer.getvalue(),
                file_name=f"attendance_{sid}.csv",
                mime="text/csv",
                use_container_width=True,
            )
        with col_dl2:
            json_str = json.dumps(records, indent=2, default=str)
            st.download_button(
                label="📥 Download Attendance JSON",
                data=json_str,
                file_name=f"attendance_{sid}.json",
                mime="application/json",
                use_container_width=True,
            )

    st.markdown("<div style='margin-top: 1.5rem;'></div>", unsafe_allow_html=True)

    # 3. Instructor-Operated Manual Roster Mapping
    st.markdown("#### 🧑‍🏫 Teacher-Operated Manual Roster Mapping")
    st.caption("Map ephemeral, anonymous track IDs to verified institutional roster entries. No biometric facial recognition is performed.")

    if records:
        with st.container():
            st.markdown(
                f"""
                <div style="background-color: #ffffff; border: 1px solid {COLOR_BORDER_SUBTLE};
                            border-radius: 8px; padding: 1.2rem; margin-bottom: 1.2rem;">
                """,
                unsafe_allow_html=True,
            )

            map_c1, map_c2, map_c3, map_c4 = st.columns([1, 2, 1, 1])
            with map_c1:
                track_opts = [r["track_id"] for r in records]
                sel_track = st.selectbox(
                    "Track ID",
                    options=track_opts,
                    format_func=lambda tid: f"#P_{tid}",
                    key="map_track_sel",
                )
            with map_c2:
                # Pre-fill current roster name if mapped
                curr_mapped = next((r.get("roster_name") or "" for r in records if r["track_id"] == sel_track), "")
                s_name = st.text_input("Student Name (Roster)", value=curr_mapped, placeholder="e.g. Elena Rostova", key="map_name_inp")
            with map_c3:
                curr_id = next((r.get("student_id") or "" for r in records if r["track_id"] == sel_track), "")
                s_id = st.text_input("Student ID", value=curr_id, placeholder="e.g. STU-2041", key="map_id_inp")
            with map_c4:
                st.write("")
                st.write("")
                if st.button("Save Mapping", type="primary", use_container_width=True):
                    if not s_name.strip():
                        st.error("Student Name cannot be blank.")
                    else:
                        sess_service.map_roster_participant(
                            session_id=sid,
                            track_id=int(sel_track),
                            roster_name=s_name.strip(),
                            student_id=s_id.strip() if s_id else None,
                        )
                        st.success(f"Track #P_{sel_track} mapped to **{s_name}**.")
                        st.rerun()

            st.markdown("</div>", unsafe_allow_html=True)

    # 4. Correction & Mapping Audit Trail
    st.markdown("##### 📜 Roster Mapping Status Summary")
    mapped_count = sum(1 for r in records if r.get("roster_name"))
    unmapped_count = total_rec - mapped_count

    if unmapped_count > 0:
        render_alert_box(
            title=f"{unmapped_count} Unmapped Participant Tracks",
            message=f"There are {unmapped_count} anonymous participant tracks awaiting verified identity mapping. "
                    f"Select the corresponding Track ID above to attach student roster details.",
            level="info",
            icon="ℹ️",
        )
    else:
        if total_rec > 0:
            st.success("All participant tracks in this session have been verified and mapped to student roster identities.")
