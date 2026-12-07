"""Session selection dropdown component."""

from __future__ import annotations

from typing import Optional
import streamlit as st
from observox.database.repository import DatabaseManager
from observox.ui.styles.design_system import render_empty_state


def session_selector(
    db: DatabaseManager,
    label: str = "Select Session to Inspect:",
    key: str = "session_select",
) -> Optional[str]:
    """Render a reusable session dropdown distinguishing synthetic demo vs local classroom sessions."""
    sessions = db.list_sessions(limit=100)
    if not sessions:
        render_empty_state(
            title="No Recorded Sessions Found",
            description=(
                "Start a session in 'Session Studio' or click 'Load Synthetic Demo' in the sidebar "
                "to explore classroom attendance and multimodal analytics."
            ),
            icon="📊",
        )
        return None

    default_id = st.session_state.get("selected_session_id") or st.session_state.get("current_session_id")
    sess_ids = [s["id"] for s in sessions]
    default_idx = sess_ids.index(default_id) if default_id in sess_ids else 0

    meta_map = {s["id"]: s for s in sessions}

    def _format_sess(sid: str) -> str:
        s = meta_map.get(sid, {})
        origin = "DEMO" if s.get("is_demo") else "LOCAL"
        status = str(s.get("status", "")).upper()
        title = s.get("title", "Session")
        subj = s.get("subject", "General")
        return f"[{origin} | {status}] {title} — {subj} ({sid[:12]})"

    selected = st.selectbox(
        label,
        options=sess_ids,
        index=default_idx,
        format_func=_format_sess,
        key=key,
    )
    st.session_state["selected_session_id"] = selected
    return selected
