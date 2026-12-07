"""Sidebar workspace navigation, theme selector, telemetry status, and synthetic demo launcher."""

from __future__ import annotations

from contextlib import suppress
import sys
import time
from typing import Dict, List, Tuple
import streamlit as st

from observox.analytics.reporting import generate_synthetic_demo_session
from observox.config.settings import APP_VERSION, AppConfig, get_config
from observox.database.repository import DatabaseManager
from observox.ui.styles.design_system import get_theme_tokens, render_status_badge


NAV_ITEMS: List[Tuple[str, str]] = [
    ("overview", "📊 Overview Dashboard"),
    ("session-studio", "📹 Session Studio"),
    ("attendance", "📋 Attendance Manager"),
    ("analytics", "🧠 Multimodal Analytics"),
    ("assistant", "💡 AI Teaching Assistant"),
    ("history", "🗂️ Session History"),
    ("reports", "📑 Reports & Exports"),
    ("research", "🔬 Research & MLOps"),
    ("settings", "⚙️ Settings"),
    ("privacy", "🔒 Privacy Center"),
    ("diagnostics", "🩺 System Diagnostics"),
]

NAV_SLUGS = [slug for slug, _ in NAV_ITEMS]
NAV_LABELS: Dict[str, str] = dict(NAV_ITEMS)


def render_sidebar(db: DatabaseManager, config: AppConfig | None = None) -> str:
    """Render sidebar workspace navigation, theme toggle, live status, and quick synthetic demo launcher.

    Returns:
        str: Active workspace slug selected by the user.
    """
    cfg = config or get_config()

    # Initialize active navigation slug and theme from query params BEFORE loading theme tokens
    if "active_nav" not in st.session_state:
        qp_page = st.query_params.get("page", "overview")
        st.session_state["active_nav"] = qp_page if qp_page in NAV_SLUGS else "overview"
    if "ui_theme" not in st.session_state:
        qp_theme = st.query_params.get("theme", "light")
        st.session_state["ui_theme"] = qp_theme if qp_theme in ("light", "dark") else "light"

    t = get_theme_tokens()

    with st.sidebar:
        st.markdown(
            f"<div style='font-size: 1.05rem; font-weight: 700; color: {t['text_primary']}; margin-bottom: 0.4rem;'>"
            f"🎓 OBSERVOX Navigation</div>",
            unsafe_allow_html=True,
        )

        # Workspace radio navigation
        current_slug = st.session_state.get("active_nav", "overview")
        if current_slug not in NAV_SLUGS:
            current_slug = "overview"

        selected_slug = st.radio(
            "Workspace",
            options=NAV_SLUGS,
            index=NAV_SLUGS.index(current_slug),
            format_func=lambda s: NAV_LABELS[s],
            label_visibility="collapsed",
            key="sidebar_nav_radio",
        )
        if selected_slug != st.session_state.get("active_nav"):
            st.session_state["active_nav"] = selected_slug
            with suppress(Exception):
                st.query_params["page"] = selected_slug

        st.divider()

        # Live Session Telemetry Card
        is_active = st.session_state.get("session_active", False)
        is_paused = st.session_state.get("session_paused", False)
        active_sid = st.session_state.get("current_session_id", "—")

        if is_active:
            accum = float(st.session_state.get("session_accumulated_seconds", 0.0))
            if not is_paused and st.session_state.get("session_start_time"):
                elapsed = int(time.time() - st.session_state["session_start_time"] + accum)
            else:
                elapsed = int(accum)
            mins, secs = divmod(elapsed, 60)
            badge_html = render_status_badge(
                "PAUSED" if is_paused else "RECORDING", "warning" if is_paused else "danger"
            )
            st.markdown(
                f"""
                <div style="background-color: #fef2f2; border: 1px solid #fecaca; border-radius: 6px; padding: 0.7rem; margin-bottom: 0.7rem;">
                    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px;">
                        <span style="font-size: 0.72rem; font-weight: 700; color: #991b1b;">SESSION STATUS</span>
                        {badge_html}
                    </div>
                    <div style="font-size: 0.8rem; font-weight: 600; color: #0f172a;">ID: <code>{str(active_sid)[:14]}</code></div>
                    <div style="font-size: 0.78rem; color: #475569; font-variant-numeric: tabular-nums;">Elapsed: <strong>{mins:02d}:{secs:02d}</strong></div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            mode_badge = render_status_badge(
                "DEMO MODE" if cfg.demo_mode else "STANDBY", "warning" if cfg.demo_mode else "neutral"
            )
            st.markdown(
                f"""
                <div style="background-color: {t["bg_card"]}; border: 1px solid {t["border_subtle"]}; border-radius: 6px; padding: 0.6rem 0.7rem; margin-bottom: 0.7rem;">
                    <div style="display: flex; justify-content: space-between; align-items: center;">
                        <span style="font-size: 0.72rem; font-weight: 600; color: {t["text_muted"]};">SYSTEM STATE</span>
                        {mode_badge}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        # Quick Synthetic Demo Action
        if st.button(
            "🚀 Load Synthetic Demo", use_container_width=True, type="primary", key="sidebar_demo_btn"
        ):
            with st.spinner("Generating synthetic demo session..."):
                demo_id = generate_synthetic_demo_session(db)
                st.session_state["selected_session_id"] = demo_id
                st.session_state["current_session_id"] = demo_id
                st.success(f"Loaded demo `{demo_id}`")
                st.rerun()

        # Theme Switcher (Light / Dark)
        theme_choice = st.selectbox(
            "Appearance Theme",
            options=["light", "dark"],
            index=0 if st.session_state.get("ui_theme", "light") == "light" else 1,
            format_func=lambda x: "☀️ Light (Clinical Slate)" if x == "light" else "🌙 Dark (Night Studio)",
            key="ui_theme_select",
        )
        if theme_choice != st.session_state.get("ui_theme", "light"):
            st.session_state["ui_theme"] = theme_choice
            st.rerun()

        st.divider()
        st.caption(
            f"Mode: `{'Demo' if cfg.demo_mode else 'Local-First'}` | "
            f"v{APP_VERSION} | Py `{sys.version.split()[0]}`"
        )

    return selected_slug
