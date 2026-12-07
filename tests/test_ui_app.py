"""Streamlit AppTest integration suite verifying all 11 workspaces and interactive UI workflows."""

from __future__ import annotations

from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest

from observox.analytics.reporting import generate_synthetic_demo_session
from observox.config.settings import PROJECT_ROOT, get_config
from observox.database.models import init_db
from observox.database.repository import DatabaseManager

APP_PATH = str(PROJECT_ROOT / "app.py")


ALL_PAGE_SLUGS = [
    "overview",
    "session-studio",
    "attendance",
    "analytics",
    "assistant",
    "history",
    "reports",
    "research",
    "settings",
    "privacy",
    "diagnostics",
]


@pytest.fixture()
def isolated_ui_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> DatabaseManager:
    """Provide an isolated SQLite database path cleanly bound via env vars."""
    db_file = tmp_path / "ui_test.db"
    monkeypatch.setenv("OBSERVOX_DATABASE_PATH", str(db_file))
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    get_config(force_reload=True)
    init_db(db_file)
    return DatabaseManager(db_file)


@pytest.mark.parametrize("page_slug", ALL_PAGE_SLUGS)
def test_all_pages_render_cleanly_empty_db(isolated_ui_db: DatabaseManager, page_slug: str) -> None:
    """Every workspace must render without exceptions even when the database is empty."""
    at = AppTest.from_file(APP_PATH, default_timeout=15)
    at.query_params["page"] = page_slug
    at.run()
    assert not at.exception, f"Page '{page_slug}' raised exception: {at.exception}"


def test_all_pages_render_with_populated_demo_sessions(isolated_ui_db: DatabaseManager) -> None:
    """Populate synthetic demo sessions and verify every workspace renders charts/tables cleanly."""
    generate_synthetic_demo_session(isolated_ui_db)
    generate_synthetic_demo_session(isolated_ui_db)

    for slug in ALL_PAGE_SLUGS:
        at = AppTest.from_file(APP_PATH, default_timeout=15)
        at.query_params["page"] = slug
        at.run()
        assert not at.exception, f"Populated page '{slug}' raised: {at.exception}"


def test_sidebar_demo_launcher_and_dark_theme_toggle(isolated_ui_db: DatabaseManager) -> None:
    """Clicking Load Synthetic Demo populates a demo session and switching theme applies Dark Mode."""
    at = AppTest.from_file(APP_PATH, default_timeout=15)
    at.query_params["page"] = "overview"
    at.run()
    assert not at.exception

    # Trigger sidebar demo button
    at.button(key="sidebar_demo_btn").click().run()
    assert not at.exception
    sessions = isolated_ui_db.list_sessions()
    assert len(sessions) >= 1
    assert any(s.get("is_demo") == 1 for s in sessions)

    # Toggle Dark Theme
    at.selectbox(key="ui_theme_select").select("dark").run()
    assert not at.exception
    assert at.session_state["ui_theme"] == "dark"


def test_attendance_teacher_confirmation_creates_audit_correction(isolated_ui_db: DatabaseManager) -> None:
    """Teacher confirmation workflow writes immutable audit log row and updates attendance record."""
    sid = generate_synthetic_demo_session(isolated_ui_db)

    at = AppTest.from_file(APP_PATH, default_timeout=15)
    at.query_params["page"] = "attendance"
    at.run()
    assert not at.exception

    at.text_input(key="corr_reason_inp").input("Verified student seated near whiteboard").run()
    at.button(key="btn_save_correction").click().run()
    assert not at.exception

    corrections = isolated_ui_db.get_attendance_corrections(sid)
    assert len(corrections) == 1
    assert corrections[0]["reason"] == "Verified student seated near whiteboard"

    records = isolated_ui_db.get_attendance_records(sid)
    assert any(r.get("is_confirmed") == 1 for r in records)


def test_settings_validation_and_persistence_and_reset(isolated_ui_db: DatabaseManager) -> None:
    """Settings workspace catches invalid zero fusion weights, persists valid configs, and resets cleanly."""
    at = AppTest.from_file(APP_PATH, default_timeout=15)
    at.query_params["page"] = "settings"
    at.run()
    assert not at.exception

    # Invalid configuration: all three fusion weights set to zero
    at.slider(key="set_w_v").set_value(0.0).run()
    at.slider(key="set_w_a").set_value(0.0).run()
    at.slider(key="set_w_m").set_value(0.0).run()
    assert any("cannot all be zero" in err.value.lower() for err in at.error)

    # Restore valid weights and persist to DB
    at.slider(key="set_w_v").set_value(0.5).run()
    at.button(key="btn_save_settings").click().run()
    assert not at.exception
    saved = isolated_ui_db.load_settings().get("user_overrides")
    assert saved is not None
    assert pytest.approx(saved["fusion"]["weight_visual_presence"]) == 0.5

    # Reset back to defaults
    at.button(key="btn_reset_settings").click().run()
    assert not at.exception
    assert isolated_ui_db.load_settings() == {}


def test_privacy_demo_purge_preserves_local_sessions(isolated_ui_db: DatabaseManager) -> None:
    """Purging synthetic demos removes only is_demo=1 records and keeps private local sessions intact."""
    generate_synthetic_demo_session(isolated_ui_db)
    isolated_ui_db.create_session(
        session_id="sess-local-private-1",
        title="Private Physics Seminar",
        subject="Physics 201",
        session_type="interactive_seminar",
        is_demo=False,
    )

    at = AppTest.from_file(APP_PATH, default_timeout=15)
    at.query_params["page"] = "privacy"
    at.run()
    assert not at.exception

    at.checkbox(key="chk_purge_demos").check().run()
    at.button(key="btn_purge_demos").click().run()
    assert not at.exception

    remaining = isolated_ui_db.list_sessions()
    assert len(remaining) == 1
    assert remaining[0]["id"] == "sess-local-private-1"
    assert remaining[0]["is_demo"] == 0


def test_session_studio_synthetic_simulation_and_history_filters(isolated_ui_db: DatabaseManager) -> None:
    """Running Session Studio synthetic simulation generates attendance + analytics and renders cleanly in History."""
    at = AppTest.from_file(APP_PATH, default_timeout=20)
    at.query_params["page"] = "session-studio"
    at.run()
    assert not at.exception

    # Run short synthetic classroom simulation
    at.slider(key="sim_steps_slider").set_value(6).run()
    at.button(key="btn_run_sim").click().run()
    assert not at.exception

    sessions = isolated_ui_db.list_sessions()
    assert len(sessions) >= 1
    sim_sid = sessions[0]["id"]
    assert len(isolated_ui_db.get_attendance_records(sim_sid)) >= 1
    assert len(isolated_ui_db.get_fusion_scores(sim_sid)) >= 1

    # Verify History filter transitions work cleanly without exception
    at_hist = AppTest.from_file(APP_PATH, default_timeout=15)
    at_hist.query_params["page"] = "history"
    at_hist.run()
    assert not at_hist.exception

    at_hist.selectbox(key="hist_origin").select("Synthetic Demo").run()
    assert not at_hist.exception
    at_hist.text_input(key="hist_search").input("NO_SUCH_XYZ_SESSION").run()
    assert not at_hist.exception


def test_attendance_roster_mapping_and_filters(isolated_ui_db: DatabaseManager) -> None:
    """Manual roster mapping updates participant record and attendance search/filters execute cleanly."""
    sid = generate_synthetic_demo_session(isolated_ui_db)

    at = AppTest.from_file(APP_PATH, default_timeout=15)
    at.query_params["page"] = "attendance"
    at.run()
    assert not at.exception

    at.text_input(key="map_name_inp").input("Alex Rivera").run()
    at.text_input(key="map_id_inp").input("STU-778").run()
    at.button(key="btn_save_roster_map").click().run()
    assert not at.exception

    records = isolated_ui_db.get_attendance_records(sid)
    assert any(r.get("roster_name") == "Alex Rivera" and r.get("student_id") == "STU-778" for r in records)

    # Exercise search & filter controls
    at.text_input(key="att_search_inp").input("Rivera").run()
    assert not at.exception
    at.selectbox(key="att_status_filter").select("present").run()
    assert not at.exception


def test_assistant_feedback_and_reevaluation(isolated_ui_db: DatabaseManager) -> None:
    """AI Teaching Assistant persists feedback and re-evaluates timelines cleanly under context changes."""
    sid = generate_synthetic_demo_session(isolated_ui_db)

    at = AppTest.from_file(APP_PATH, default_timeout=15)
    at.query_params["page"] = "assistant"
    at.run()
    assert not at.exception

    # Re-evaluate under interactive seminar context
    at.selectbox(key="asst_context_mode").select("interactive_seminar").run()
    at.button(key="btn_reeval_assistant").click().run()
    assert not at.exception

    # Click Helpful feedback button if suggestions exist
    up_buttons = [b for b in at.button if b.key and b.key.startswith("btn_asst_up_")]
    if up_buttons:
        up_buttons[0].click().run()
        assert not at.exception
        fb_rows = isolated_ui_db.feedback.get_feedback_by_session(sid)
        assert len(fb_rows) >= 1
