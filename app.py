"""OBSERVOX — Multimodal Classroom Attendance & Observation Agent (v2.0.0).

Clean Streamlit SaaS presentation controller with sidebar workspace routing,
Light/Dark theme support, persisted settings loading, and zero hardware assumptions.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure src/ is on sys.path for local runs and hosted demo deployment
PROJECT_ROOT = Path(__file__).resolve().parent
SRC_DIR = str(PROJECT_ROOT / "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import streamlit as st

from observox.config.logging_config import setup_logger
from observox.config.settings import APP_VERSION, AppConfig, get_config
from observox.database.models import init_db
from observox.database.repository import DatabaseManager
from observox.ui.components import render_header, render_sidebar
from observox.ui.views import (
    render_analytics_section,
    render_assistant_section,
    render_attendance_section,
    render_dashboard_overview,
    render_diagnostics_section,
    render_history_section,
    render_privacy_center,
    render_research_workspace,
    render_session_reports,
    render_session_section,
    render_settings_section,
)


def main() -> None:
    """Main application layout controller routing all workspaces via sidebar navigation."""
    st.set_page_config(
        page_title=f"OBSERVOX v{APP_VERSION} — Classroom Intelligence Platform",
        page_icon="🎓",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    if "observox_config" not in st.session_state:
        base_cfg = get_config()
        st.session_state["observox_config"] = base_cfg

    config: AppConfig = st.session_state["observox_config"]
    config.ensure_directories()

    # Initialize persistence, migrations (v1-v3), and structured logging (fix setup_logger args)
    init_db(config.storage.database_path)
    db = DatabaseManager(config.storage.database_path)
    setup_logger(
        "observox.app",
        log_level=config.log_level,
        log_file=config.storage.log_dir / "observox.log",
    )

    # Apply persisted settings once on fresh session start
    if "persisted_settings_loaded" not in st.session_state:
        saved = db.load_settings().get("user_overrides")
        if isinstance(saved, dict):
            config = config.with_overrides(
                vision_overrides=saved.get("vision"),
                audio_overrides=saved.get("audio"),
                attendance_overrides=saved.get("attendance"),
                fusion_overrides=saved.get("fusion"),
                privacy_overrides=saved.get("privacy"),
                top_level_overrides=saved.get("top_level"),
            )
            st.session_state["observox_config"] = config
        st.session_state["persisted_settings_loaded"] = True

    # Render sidebar navigation & top operational banner
    active_page = render_sidebar(db, config)
    render_header(demo_mode=config.demo_mode)

    # Route cleanly to active workspace
    if active_page == "overview":
        render_dashboard_overview(db, config)
    elif active_page == "session-studio":
        render_session_section(db, config)
    elif active_page == "attendance":
        render_attendance_section(db)
    elif active_page == "analytics":
        render_analytics_section(db, config)
    elif active_page == "assistant":
        render_assistant_section(db, config)
    elif active_page == "history":
        render_history_section(db, config)
    elif active_page == "reports":
        render_session_reports(db, config)
    elif active_page == "research":
        render_research_workspace(db, config)
    elif active_page == "settings":
        updated_cfg = render_settings_section(db, config)
        st.session_state["observox_config"] = updated_cfg
    elif active_page == "privacy":
        updated_priv_cfg = render_privacy_center(db, config)
        st.session_state["observox_config"] = updated_priv_cfg
    elif active_page == "diagnostics":
        render_diagnostics_section(db, config)
    else:
        render_dashboard_overview(db, config)


if __name__ == "__main__":
    main()
