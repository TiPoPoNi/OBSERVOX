"""Workspace 3: Attendance Manager (Roster Mapping, Confirmations, Corrections & Audit History)."""

from __future__ import annotations

import io
import json
from typing import Optional
import pandas as pd
import streamlit as st

from observox.database.repository import DatabaseManager
from observox.services.session_service import SessionService
from observox.ui.components.selectors import session_selector
from observox.ui.styles.design_system import (
    render_alert_box,
    render_empty_state,
    render_section_heading,
)


def render_attendance_section(
    db: DatabaseManager,
    session_service: Optional[SessionService] = None,
) -> None:
    """Render Attendance Manager with teacher confirmation queue, CSV roster import, manual corrections, and audit history."""
    sess_service = session_service or SessionService(db)

    render_section_heading(
        title="Attendance Manager",
        subtitle="Teacher-assisted attendance verification distinguishing automated presence estimates from human-confirmed attendance.",
        badge_text="Human-in-the-Loop",
        badge_status="success",
    )

    render_alert_box(
        title="Policy Notice: Observed Presence vs. Confirmed Attendance",
        message="Computer vision tracks are temporary anonymous coordinates only. Missing detections may indicate camera occlusion or "
        "seating blind spots and are NEVER proof of absence. Instructors retain sole authority to confirm or adjust attendance records.",
        level="info",
        icon="ℹ️",
    )

    sid = session_selector(db, label="Select Session to Manage Attendance:", key="sel_sess_attendance")
    if not sid:
        return

    records = db.get_attendance_records(sid)
    corrections = db.get_attendance_corrections(sid)

    def _norm_status(s: str) -> str:
        return str(s or "").strip().lower().replace(" ", "_")

    # 1. Executive KPIs
    total_rec = len(records)
    present_cnt = sum(
        1
        for r in records
        if _norm_status(r["status"]) in ("present", "confirmed_present", "present_confirmed")
    )
    confirmed_cnt = sum(1 for r in records if r.get("is_confirmed"))
    pending_queue_cnt = sum(
        1 for r in records if not r.get("is_confirmed") or "pending" in _norm_status(r["status"])
    )
    rate = (present_cnt / total_rec * 100.0) if total_rec > 0 else 0.0

    k1, k2, k3, k4, k5 = st.columns(5)
    with k1:
        st.metric("Observed Tracks", total_rec)
    with k2:
        st.metric("Present Estimate", present_cnt, f"{rate:.1f}% Rate")
    with k3:
        st.metric("Teacher Confirmed", confirmed_cnt, f"{total_rec - confirmed_cnt} Unconfirmed")
    with k4:
        st.metric("Pending Queue", pending_queue_cnt)
    with k5:
        st.metric("Audit Corrections", len(corrections))

    st.markdown("<div style='margin-top: 0.9rem;'></div>", unsafe_allow_html=True)

    # 2. Search & Status Filtering
    f_col1, f_col2 = st.columns([2, 1])
    with f_col1:
        search_q = (
            st.text_input(
                "Search Student Name, Student ID, or Track ID",
                placeholder="e.g. Alice, DEMO-001, #P_1...",
                key="att_search_inp",
            )
            .strip()
            .lower()
        )
    with f_col2:
        status_filter = st.selectbox(
            "Filter Queue",
            options=["all", "pending_review", "confirmed", "present", "insufficient"],
            format_func=lambda k: {
                "all": "All Records",
                "pending_review": "Pending Teacher Confirmation Queue",
                "confirmed": "Teacher-Confirmed Only",
                "present": "Present / Confirmed Present",
                "insufficient": "Insufficient Presence",
            }[k],
            key="att_status_filter",
        )

    filtered = []
    for r in records:
        st_norm = _norm_status(r["status"])
        if status_filter == "pending_review" and r.get("is_confirmed") and "pending" not in st_norm:
            continue
        if status_filter == "confirmed" and not r.get("is_confirmed"):
            continue
        if status_filter == "present" and st_norm not in (
            "present",
            "confirmed_present",
            "present_confirmed",
        ):
            continue
        if status_filter == "insufficient" and "insufficient" not in st_norm:
            continue

        if search_q:
            haystack = f"#p_{r['track_id']} {r.get('roster_name') or ''} {r.get('student_id') or ''}".lower()
            if search_q not in haystack:
                continue
        filtered.append(r)

    if not filtered:
        render_empty_state(
            title="No Matching Attendance Records",
            description="No participant tracks match your current filter criteria or this session has no recorded visual tracks yet.",
            icon="📋",
        )
    else:
        ledger_rows = [
            {
                "Track ID": f"#P_{r['track_id']}",
                "Roster Name": r.get("roster_name") or "— (Unmapped)",
                "Student ID": r.get("student_id") or "—",
                "Observed / Status": str(r["status"]).replace("_", " ").title(),
                "Verification": f"Confirmed ({r.get('confirmed_by') or 'Instructor'})"
                if r.get("is_confirmed")
                else "Estimate Pending Review",
                "Duration": f"{r['presence_duration_seconds']:.1f} s",
                "Presence %": f"{r['presence_percentage']:.1f}%",
                "Intervals": r.get("detection_intervals", 0),
                "Notes": r.get("notes") or "",
            }
            for r in filtered
        ]
        df_records = pd.DataFrame(ledger_rows)
        st.dataframe(df_records, use_container_width=True, hide_index=True)

        dl1, dl2 = st.columns(2)
        with dl1:
            csv_buf = io.StringIO()
            df_records.to_csv(csv_buf, index=False)
            st.download_button(
                label="📥 Export Filtered Attendance (CSV)",
                data=csv_buf.getvalue(),
                file_name=f"attendance_{sid}.csv",
                mime="text/csv",
                use_container_width=True,
            )
        with dl2:
            st.download_button(
                label="📥 Export Attendance Ledger (JSON)",
                data=json.dumps(filtered, indent=2, default=str),
                file_name=f"attendance_{sid}.json",
                mime="application/json",
                use_container_width=True,
            )

    st.markdown("<div style='margin-top: 1.2rem;'></div>", unsafe_allow_html=True)

    # 3. Workflows Tabs: Confirmation/Correction | Roster Mapping & CSV Import | Correction History
    wf_tabs = st.tabs(
        [
            "✅ Teacher Confirmation & Correction",
            "🧑‍🏫 Manual Roster Mapping & CSV Import",
            "📜 Correction Audit History",
        ]
    )

    with wf_tabs[0]:
        st.markdown("##### Confirm Observed Presence or Record Manual Correction")
        if not records:
            st.info("Finalize or load a session with participant tracks before recording confirmations.")
        else:
            c1, c2, c3 = st.columns(3)
            with c1:
                track_opts = [r["track_id"] for r in records]
                corr_track = st.selectbox(
                    "Participant Track",
                    options=track_opts,
                    format_func=lambda tid: (
                        f"#P_{tid} — "
                        f"{next((r.get('roster_name') or 'Unmapped' for r in records if r['track_id'] == tid), '')}"
                    ),
                    key="corr_track_sel",
                )
            with c2:
                new_status = st.selectbox(
                    "Confirmed Attendance Status",
                    options=[
                        "Confirmed Present",
                        "Excused",
                        "Absent",
                        "Insufficient Presence",
                        "Pending Confirmation",
                    ],
                    key="corr_new_status",
                )
            with c3:
                actor_name = st.text_input("Instructor Name / Initials", value="Instructor", key="corr_actor")

            corr_reason = st.text_input(
                "Verification / Correction Justification",
                placeholder="e.g. Student verified seated in back row / excused medical absence",
                key="corr_reason_inp",
            )
            if st.button("Confirm & Log Attendance Decision", type="primary", key="btn_save_correction"):
                if not corr_reason.strip():
                    st.error("Please provide a short justification reason for audit traceability.")
                else:
                    db.confirm_or_correct_attendance(
                        session_id=sid,
                        track_id=int(corr_track),
                        new_status=new_status,
                        reason=corr_reason.strip(),
                        corrected_by=actor_name.strip() or "Instructor",
                    )
                    st.success(f"Confirmed Track #P_{corr_track} as **{new_status}**.")
                    st.rerun()

    with wf_tabs[1]:
        st.markdown("##### Assign Anonymous Track IDs to Roster Names")
        if records:
            m1, m2, m3, m4 = st.columns([1, 2, 1, 1])
            with m1:
                sel_track = st.selectbox(
                    "Track ID",
                    options=[r["track_id"] for r in records],
                    format_func=lambda tid: f"#P_{tid}",
                    key="map_track_sel",
                )
            with m2:
                curr_name = next(
                    (r.get("roster_name") or "" for r in records if r["track_id"] == sel_track), ""
                )
                s_name = st.text_input(
                    "Student Name", value=curr_name, placeholder="e.g. Alex Mercer", key="map_name_inp"
                )
            with m3:
                curr_id = next((r.get("student_id") or "" for r in records if r["track_id"] == sel_track), "")
                s_id = st.text_input(
                    "Student ID", value=curr_id, placeholder="e.g. STU-102", key="map_id_inp"
                )
            with m4:
                st.write("")
                st.write("")
                if st.button(
                    "Save Roster Mapping", type="primary", use_container_width=True, key="btn_save_roster_map"
                ):
                    if not s_name.strip():
                        st.error("Student Name cannot be empty.")
                    else:
                        sess_service.map_roster_participant(
                            session_id=sid,
                            track_id=int(sel_track),
                            roster_name=s_name.strip(),
                            student_id=s_id.strip() if s_id else None,
                        )
                        st.success(f"Mapped #P_{sel_track} to **{s_name.strip()}**.")
                        st.rerun()

        st.markdown("##### Bulk CSV Roster Import (`track_id, roster_name, student_id, notes`)")
        roster_file = st.file_uploader("Upload Roster CSV", type=["csv"], key="roster_csv_uploader")
        if roster_file is not None:
            try:
                raw_bytes = roster_file.read(2 * 1024 * 1024)
                from observox.utils.security import validate_file_magic_bytes

                validate_file_magic_bytes(raw_bytes[:64], ".csv")
                csv_text = raw_bytes.decode("utf-8")
                if st.button("Import CSV Roster into Session", key="btn_import_roster_csv"):
                    mapped_cnt = db.import_roster_csv(sid, csv_text)
                    st.success(f"Imported and mapped {mapped_cnt} roster entries cleanly.")
                    st.rerun()
            except Exception as exc:
                st.error(f"CSV roster validation failed: {exc}")

    with wf_tabs[2]:
        st.markdown("##### Immutable Attendance Correction Audit Log")
        if not corrections:
            st.info("No manual confirmations or corrections have been logged for this session yet.")
        else:
            df_corr = pd.DataFrame(
                [
                    {
                        "Timestamp (UTC)": c["created_at"][:19].replace("T", " "),
                        "Track": f"#P_{c['track_id']}",
                        "Student": c.get("roster_name") or "Unmapped",
                        "Previous Status": c.get("previous_status") or "—",
                        "New Status": c["new_status"],
                        "Reason": c["reason"],
                        "Verified By": c["corrected_by"],
                    }
                    for c in corrections
                ]
            )
            st.dataframe(df_corr, use_container_width=True, hide_index=True)
