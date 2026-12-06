"""OBSERVOX — Multimodal Classroom Attendance & Pedagogical Observation Agent.

Entry point application layout controller orchestrating the 7 core workspaces:
1. Dashboard Overview
2. Live Session Workspace
3. Attendance Workspace
4. Intelligence & Activity Workspace
5. Research & MLOps Platform
6. Reports & Exports
7. Settings & Privacy Governance
"""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure src/ is on sys.path for local runs and Streamlit Cloud deployment
PROJECT_ROOT = Path(__file__).resolve().parent
SRC_DIR = str(PROJECT_ROOT / "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import streamlit as st

from observox.config.logging_config import setup_logger
from observox.config.settings import AppConfig, get_config
from observox.database.models import init_db
from observox.database.repository import DatabaseManager
from observox.ui.components import render_header, render_sidebar
from observox.ui.views import (
    render_analytics_section,
    render_attendance_section,
    render_dashboard_overview,
    render_research_workspace,
    render_session_reports,
    render_session_section,
    render_settings_section,
)


def main() -> None:
    """Main application layout controller orchestrating the 7 workspaces."""
    st.set_page_config(
        page_title="OBSERVOX — Classroom Intelligence Platform",
        page_icon="🎓",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    # Initialize configuration with session state persistence for dynamic settings overrides
    if "observox_config" not in st.session_state:
        st.session_state["observox_config"] = get_config()

    config: AppConfig = st.session_state["observox_config"]
    config.ensure_directories()

    # Initialize persistence and structured logging
    init_db(config.storage.database_path)
    db = DatabaseManager(config.storage.database_path)
    logger = setup_logger("observox.app", config.storage.log_dir / "observox.log")

    # Top brand banner with CSS injection and sidebar telemetry
    render_header()
    render_sidebar(db)

    # Primary 7 application workspaces
    workspaces = st.tabs(
        [
            "📊 Overview",
            "📹 Live Session",
            "📋 Attendance",
            "🧠 Intelligence & Activity",
            "🔬 Research & MLOps",
            "📑 Reports & Exports",
            "⚙️ Settings & Privacy",
        ]
    )

    with workspaces[0]:
        render_dashboard_overview(db, config)

    with workspaces[1]:
        render_session_section(db, config)

    with workspaces[2]:
        render_attendance_section(db, config)

    with workspaces[3]:
        render_analytics_section(db, config)

    with workspaces[4]:
        render_research_workspace(db, config)

    with workspaces[5]:
        render_session_reports(db, config)

    with workspaces[6]:
        updated_config = render_settings_section(db, config)
        st.session_state["observox_config"] = updated_config


if __name__ == "__main__":
    main()
