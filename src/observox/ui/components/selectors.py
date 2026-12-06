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
    """Render a reusable session dropdown and return the selected session ID."""
    sessions = db.list_sessions(limit=100)
    if not sessions:
        render_empty_state(
            title="No Recorded Sessions Found",
            description="Start a live recording in the 'Live Session' workspace or load a synthetic classroom demo to inspect analytics.",
            icon="📊",
        )
        return None

    default_id = st.session_state.get("selected_session_id") or st.session_state.get("current_session_id")
    sess_ids = [s["id"] for s in sessions]
    default_idx = 0
    if default_id in sess_ids:
        default_idx = sess_ids.index(default_id)

    selected = st.selectbox(
        label,
        options=sess_ids,
        index=default_idx,
        format_func=lambda sid: (
            f"[{next((s['status'] for s in sessions if s['id'] == sid), '').upper()}] "
            f"{next((s['title'] for s in sessions if s['id'] == sid), 'Session')} "
            f"({sid[:8]}...)"
        ),
        key=key,
    )
    st.session_state["selected_session_id"] = selected
    return selected
