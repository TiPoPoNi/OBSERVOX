"""Sidebar navigation and quick action components."""

from __future__ import annotations

import sys
import time
import streamlit as st

from observox.analytics.reporting import generate_synthetic_demo_session
from observox.config.settings import get_config
from observox.core.schemas.session import SessionStatus
from observox.database.repository import DatabaseManager
from observox.ui.styles.design_system import render_status_badge


def render_sidebar(db: DatabaseManager) -> None:
    """Render refined sidebar system info, live telemetry, and synthetic demo launcher."""
    config = get_config()

    with st.sidebar:
        # 1. System Status Card
        is_active = st.session_state.get("session_active", False)
        active_sid = st.session_state.get("current_session_id", "—")

        st.markdown("#### ⚡ System Telemetry")
        if is_active:
            elapsed = int(time.time() - (st.session_state.get("session_start_time") or time.time()))
            mins, secs = divmod(elapsed, 60)
            badge_html = render_status_badge("LIVE RECORDING", "danger")
            st.markdown(
                f"""
                <div style="background-color: #fef2f2; border: 1px solid #fecaca; border-radius: 6px; padding: 0.75rem; margin-bottom: 0.8rem;">
                    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px;">
                        <span style="font-size: 0.78rem; font-weight: 600; color: #991b1b;">STATUS</span>
                        {badge_html}
                    </div>
                    <div style="font-size: 0.85rem; font-weight: 700; color: #0f172a;">Session: <code>{active_sid[:12]}...</code></div>
                    <div style="font-size: 0.8rem; color: #475569; font-variant-numeric: tabular-nums;">Elapsed: <strong>{mins:02d}:{secs:02d}</strong></div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            badge_html = render_status_badge("STANDBY", "neutral")
            st.markdown(
                f"""
                <div style="background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; padding: 0.65rem; margin-bottom: 0.8rem;">
                    <div style="display: flex; justify-content: space-between; align-items: center;">
                        <span style="font-size: 0.78rem; font-weight: 600; color: #64748b;">SYSTEM STATUS</span>
                        {badge_html}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        # 2. Subsystem Capabilities
        st.markdown("##### Subsystem Engines")
        st.markdown(
            """
            - 🎯 **Anonymous Vision:** Spatial tracking & presence
            - 🎙️ **Acoustic Analytics:** Ambient sound & VAD trends
            - ⚡ **Multimodal Fusion:** Observable activity index
            - 💡 **Pedagogical Agent:** Context-aware teaching cues
            - 🔬 **MLOps Platform:** Model registry & evaluation
            """
        )

        st.divider()

        # 3. Quick Actions
        st.markdown("##### Quick Actions")
        if st.button("🚀 Load Synthetic Demo Session", use_container_width=True, type="primary"):
            with st.spinner("Generating reproducible multimodal demonstration session..."):
                demo_id = generate_synthetic_demo_session(db)
                st.session_state["selected_session_id"] = demo_id
                st.session_state["current_session_id"] = demo_id
                st.success(f"Loaded demo session `{demo_id}`")
                st.rerun()

        st.divider()

        # 4. Privacy & Compliance Guarantee
        st.markdown("##### 🔒 Privacy Architecture")
        st.markdown(
            """
            <div style="font-size: 0.8rem; color: #475569; line-height: 1.5; background: #ffffff; padding: 0.7rem; border: 1px solid #e2e8f0; border-radius: 6px;">
                ✓ <strong>100% Local Inference:</strong> Zero cloud upload.<br>
                ✓ <strong>No Biometric Recognition:</strong> Ephemeral tracks only.<br>
                ✓ <strong>Observable Proxies:</strong> No mental state claims.<br>
                ✓ <strong>Ephemeral Video:</strong> Frames discarded immediately.
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.caption(f"DB: `{config.storage.database_path.name}` | Python: `{sys.version.split()[0]}`")
