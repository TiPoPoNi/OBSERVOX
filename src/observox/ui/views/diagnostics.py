"""Workspace 11: System Diagnostics, Readiness Probes & Troubleshooting."""

from __future__ import annotations

import importlib
import importlib.util
import platform
import shutil
from typing import Optional
import pandas as pd
import streamlit as st

from observox.audio.capture import HAS_SOUNDDEVICE, MicrophoneCapture
from observox.config.settings import APP_VERSION, AppConfig, get_config
from observox.database.connection import get_connection
from observox.database.migrations.runner import MigrationRunner
from observox.database.repository import DatabaseManager
from observox.ui.styles.design_system import render_alert_box, render_section_heading


def render_diagnostics_section(db: DatabaseManager, config: Optional[AppConfig] = None) -> None:
    """Render live environment, dependency, database, model, binary, and device diagnostics."""
    cfg = config or get_config()

    render_section_heading(
        title="System Diagnostics",
        subtitle="Real-time verification of Python environment, dependencies, SQLite WAL database, model artifacts, FFmpeg, and local sensors.",
        badge_text=f"v{APP_VERSION}",
        badge_status="info",
    )

    # 1. Database Health & Migration Check
    try:
        latency_ms = db.ping()
        with get_connection(db.db_path) as conn:
            wal_mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
            fk_mode = conn.execute("PRAGMA foreign_keys;").fetchone()[0]
        schema_ver = MigrationRunner(db.db_path).current_version()
        db_healthy = True
    except Exception as exc:
        latency_ms = -1.0
        wal_mode = f"Error: {exc}"
        fk_mode = 0
        schema_ver = 0
        db_healthy = False

    # 2. External & Model Probes
    ffmpeg_bin = shutil.which("ffmpeg")
    face_model_ok = cfg.storage.face_model_path.exists()
    ml_clf_ok = (cfg.storage.ml_models_dir / "activity_classifier.joblib").exists()
    mic_devices = MicrophoneCapture.list_input_devices() if (HAS_SOUNDDEVICE and not cfg.demo_mode) else []

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        st.metric("Python Environment", f"{platform.python_version()}", platform.system())
    with k2:
        st.metric(
            "Database Latency",
            f"{latency_ms:.2f} ms" if db_healthy else "ERROR",
            f"Schema v{schema_ver} ({wal_mode})",
        )
    with k3:
        st.metric(
            "MediaPipe Weights",
            "Ready" if face_model_ok else "Missing",
            f"ML Clf: {'Ready' if ml_clf_ok else 'Missing'}",
        )
    with k4:
        st.metric(
            "FFmpeg / Mic Status",
            "FFmpeg OK" if ffmpeg_bin else "FFmpeg Missing",
            f"{len(mic_devices)} Mic(s)" if not cfg.demo_mode else "Demo Locked",
        )

    st.markdown("<div style='margin-top: 1rem;'></div>", unsafe_allow_html=True)

    col_d1, col_d2 = st.columns(2)

    with col_d1:
        st.markdown("#### 📦 Python Dependency Availability")
        pkg_specs = [
            "streamlit",
            "plotly",
            "pandas",
            "numpy",
            "cv2",
            "mediapipe",
            "soundfile",
            "librosa",
            "scipy",
            "sklearn",
            "fastapi",
            "pydantic",
            "httpx",
        ]
        pkg_rows = []
        for mod_name in pkg_specs:
            if importlib.util.find_spec(mod_name):
                try:
                    mod = importlib.import_module(mod_name)
                    ver = getattr(mod, "__version__", "installed")
                except Exception as exc:
                    ver = f"error: {exc}"
                pkg_rows.append({"Package": mod_name, "Status": "Available", "Version": str(ver)})
            else:
                pkg_rows.append({"Package": mod_name, "Status": "Missing", "Version": "—"})
        st.dataframe(pd.DataFrame(pkg_rows), use_container_width=True, hide_index=True)

    with col_d2:
        st.markdown("#### 🛠️ Infrastructure & Hardware Readiness")
        infra_rows = [
            {
                "Component": "Application Version",
                "Status": f"v{APP_VERSION}",
                "Details": f"Env: {cfg.env} | Demo Mode: {cfg.demo_mode}",
            },
            {
                "Component": "SQLite WAL Mode",
                "Status": "OK" if db_healthy and str(wal_mode).lower() == "wal" else str(wal_mode),
                "Details": f"Foreign Keys: {'ON' if fk_mode else 'OFF'}",
            },
            {
                "Component": "Database Path",
                "Status": "OK" if db.db_path.exists() else "New",
                "Details": str(db.db_path),
            },
            {
                "Component": "MediaPipe BlazeFace Model",
                "Status": "Ready" if face_model_ok else "Missing",
                "Details": str(cfg.storage.face_model_path),
            },
            {
                "Component": "Trained ML Artifacts",
                "Status": "Ready" if ml_clf_ok else "Not Trained",
                "Details": str(cfg.storage.ml_models_dir),
            },
            {
                "Component": "FFmpeg Binary",
                "Status": "Available" if ffmpeg_bin else "Not Installed",
                "Details": ffmpeg_bin or "Required only for extracting audio from MP4/AVI uploads",
            },
            {
                "Component": "PortAudio / SoundDevice",
                "Status": "Available" if HAS_SOUNDDEVICE else "Unavailable",
                "Details": f"{len(mic_devices)} input channel(s)"
                if mic_devices
                else "WAV upload & simulation active",
            },
            {
                "Component": "Processing Session Status",
                "Status": "Active" if st.session_state.get("session_active") else "Standby",
                "Details": str(st.session_state.get("current_session_id") or "None"),
            },
        ]
        st.dataframe(pd.DataFrame(infra_rows), use_container_width=True, hide_index=True)

    if not ffmpeg_bin:
        render_alert_box(
            title="FFmpeg Not Detected on System PATH",
            message="Video-only frame detection and standalone WAV/MP3 uploads work without FFmpeg. "
            "Install FFmpeg (`winget install Gyan.FFmpeg` on Windows or `apt install ffmpeg` on Linux) to automatically extract audio tracks from MP4 containers.",
            level="info",
            icon="🔧",
        )

    st.markdown("#### 📖 Troubleshooting Guidance")
    with st.expander("Camera Access / Webcam Initialization Issues"):
        st.markdown(
            "- **Windows:** Verify *Settings -> Privacy & Security -> Camera* grants access to desktop apps.\n"
            "- **Linux:** Add your user to the video group: `sudo usermod -aG video $USER`.\n"
            "- **Cloud / Headless Containers:** Set `OBSERVOX_DEMO_MODE=true` and use Synthetic Simulation or local media upload."
        )
    with st.expander("MediaPipe Model Weights Missing"):
        st.markdown(
            "Run `python scripts/setup_models.py --download` to fetch `blaze_face_short_range.task` cleanly into `data/models/`."
        )
    with st.expander("CLI Diagnostic Command"):
        st.code("python scripts/verify_installation.py", language="bash")
