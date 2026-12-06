"""Workspace 7: System Configuration & Privacy Controls View Controller."""

from __future__ import annotations

from typing import Any, Optional
import streamlit as st

from observox.config.settings import AppConfig, get_config
from observox.database.repository import DatabaseManager
from observox.mlops.registry import ModelRegistry, ModelStage
from observox.ui.styles.design_system import (
    COLOR_BORDER_SUBTLE,
    COLOR_PRIMARY,
    COLOR_TEXT_MUTED,
    COLOR_TEXT_PRIMARY,
    render_alert_box,
    render_section_heading,
    render_status_badge,
)


def render_settings_section(db: DatabaseManager, config: AppConfig) -> AppConfig:
    """Render system configuration parameters, hardware selectors, and privacy controls."""
    render_section_heading(
        title="Settings & System Governance",
        subtitle="Manage vision and acoustic hardware parameters, multimodal fusion weights, data retention, and privacy policies.",
        badge_text="Config Governance",
        badge_status="neutral",
    )

    settings_tabs = st.tabs(
        [
            "🎥 Vision & Audio Sensors",
            "⚡ Multimodal & Attendance Rules",
            "🏷️ Model Registry & Analytics",
            "🔒 Privacy & Data Retention",
        ]
    )

    # Tab 1: Vision & Audio Sensors
    with settings_tabs[0]:
        col_v, col_a = st.columns(2)

        with col_v:
            st.markdown("#### 🎥 Computer Vision Hardware & Tracking")
            cam_idx = st.number_input("Camera Device Index", min_value=0, max_value=5, value=0, key="set_cam_idx")
            min_det_conf = st.slider(
                "MediaPipe Detection Confidence",
                min_value=0.3,
                max_value=0.95,
                value=float(config.vision.min_detection_confidence),
                step=0.05,
                key="set_det_conf",
                help="Minimum confidence threshold required to initiate face detection bounding box.",
            )
            iou_thresh = st.slider(
                "Tracking IoU Overlap Threshold",
                min_value=0.1,
                max_value=0.7,
                value=float(config.vision.track_iou_threshold),
                step=0.05,
                key="set_iou",
                help="Intersection-over-Union threshold for spatial track continuity.",
            )
            max_inact = st.slider(
                "Max Inactive Frames Before Track Timeout",
                min_value=5,
                max_value=60,
                value=int(config.vision.track_max_inactive_frames),
                step=5,
                key="set_inact",
                help="Grace period frames before a temporarily disappeared participant track is marked inactive.",
            )

        with col_a:
            st.markdown("#### 🎙️ Acoustic Microphone & Sound Processing")
            audio_win = st.slider(
                "Audio Analysis Window (seconds)",
                min_value=1.0,
                max_value=15.0,
                value=float(config.audio.window_duration_seconds),
                step=1.0,
                key="set_aud_win",
                help="Temporal window size for RMS energy and VAD feature computation.",
            )
            rms_th = st.slider(
                "RMS Energy Activity Threshold",
                min_value=0.005,
                max_value=0.050,
                value=float(config.audio.rms_activity_threshold),
                step=0.005,
                format="%.3f",
                key="set_rms",
                help="Root-mean-square amplitude threshold distinguishing classroom speech from silence.",
            )
            target_sr = st.selectbox(
                "Audio Target Sample Rate (Hz)",
                options=[16000, 22050, 44100],
                index=0,
                key="set_target_sr",
                help="Resampling frequency for acoustic feature extraction.",
            )

    # Tab 2: Multimodal & Attendance Rules
    with settings_tabs[1]:
        col_att, col_fus = st.columns(2)

        with col_att:
            st.markdown("#### 📋 Presence Attendance Verification Rules")
            min_pct = st.slider(
                "Minimum Presence Threshold (%)",
                min_value=10.0,
                max_value=100.0,
                value=float(config.attendance.min_presence_percentage),
                step=5.0,
                key="set_min_pct",
                help="Percentage of active session time a student must be present to be marked Present.",
            )
            min_dur = st.number_input(
                "Minimum Presence Duration (seconds)",
                min_value=10,
                max_value=3600,
                value=int(config.attendance.min_presence_duration_seconds),
                step=30,
                key="set_min_dur",
            )
            max_disap = st.slider(
                "Max Temporary Disappearance Gap (seconds)",
                min_value=5.0,
                max_value=60.0,
                value=float(config.attendance.max_disappearance_seconds),
                step=5.0,
                key="set_disap",
                help="Allowable gap between detection intervals before splitting presence continuity.",
            )

        with col_fus:
            st.markdown("#### ⚡ Multimodal Signal Fusion Weights")
            w_v = st.slider(
                "Visual Presence Coverage Weight",
                min_value=0.0,
                max_value=1.0,
                value=float(config.fusion.weight_visual_presence),
                step=0.05,
                key="set_w_v",
            )
            w_a = st.slider(
                "Acoustic Speech Activity Weight",
                min_value=0.0,
                max_value=1.0,
                value=float(config.fusion.weight_audio_activity),
                step=0.05,
                key="set_w_a",
            )
            w_m = st.slider(
                "Physical Spatial Motion Weight",
                min_value=0.0,
                max_value=1.0,
                value=float(config.fusion.weight_movement),
                step=0.05,
                key="set_w_m",
            )

            total_w = w_v + w_a + w_m
            if total_w > 0:
                st.info(
                    f"**Normalized Fusion Weights:** Vision **{w_v/total_w:.2f}** | "
                    f"Audio **{w_a/total_w:.2f}** | Motion **{w_m/total_w:.2f}**"
                )
            else:
                st.warning("All weights sum to 0.0.")

    # Tab 3: Model Registry & Analytics
    with settings_tabs[2]:
        st.markdown("#### 🏷️ Active Inference Model Governance")
        st.caption("Select model versions and anomaly detection strategies.")

        mlops_dir = config.storage.models_dir / "mlops"
        registry = ModelRegistry(mlops_dir / "registry")
        models = registry.list_models()

        m_col1, m_col2 = st.columns(2)
        with m_col1:
            st.markdown("##### Classroom Pattern Classifier")
            prod_model = "Random Forest (v1.0.0)"
            st.text_input("Active Production Model", value=prod_model, disabled=True)
            st.caption("Governed via `src/observox/mlops/registry.py`")

        with m_col2:
            st.markdown("##### Anomaly Detection Strategy")
            sel_anom = st.selectbox(
                "Anomaly Detector",
                options=["Isolation Forest (Unsupervised)", "3-Sigma Heuristic (Threshold)"],
                index=0,
                key="set_anom_strategy",
            )
            st.caption("Identifies acoustic outliers and rapid activity fluctuations.")

    # Tab 4: Privacy & Data Retention
    with settings_tabs[3]:
        col_priv, col_ret = st.columns(2)

        with col_priv:
            st.markdown("#### 🔒 Privacy & Compliance Architecture")
            st.markdown(
                """
                <div style="background-color: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; padding: 1.1rem; font-size: 0.88rem; line-height: 1.6;">
                    ✓ <strong>Zero Biometric Enrollment:</strong> No face embeddings or recognition against institutional ID photos.<br>
                    ✓ <strong>Ephemeral Video Pipeline:</strong> Camera frames are processed in-memory and immediately destroyed.<br>
                    ✓ <strong>100% Local Inference:</strong> No external cloud API calls, telemetry beacons, or third-party tracking.<br>
                    ✓ <strong>Deterministic Heuristics:</strong> Pedagogical guidance generated via explainable, auditable rules.
                </div>
                """,
                unsafe_allow_html=True,
            )

        with col_ret:
            st.markdown("#### 🗄️ Historical Data Retention & Maintenance")
            st.caption("Manage local SQLite database records and prune historical observations.")

            retention_days = st.number_input("Data Retention Window (days)", min_value=1, max_value=365, value=30, key="set_retention_days")

            st.write("")
            with st.popover("🗑️ Purge Expired Historical Sessions"):
                st.warning("⚠️ **Destructive Action** — This permanently removes sessions and associated attendance telemetry older than the retention threshold.")
                confirm_purge = st.checkbox("I understand and confirm irreversible deletion of historical records.", key="chk_confirm_purge")

                if st.button("Execute Data Purge", type="primary", disabled=not confirm_purge):
                    purged_cnt = db.purge_expired_sessions(retention_days=int(retention_days))
                    st.success(f"Successfully purged {purged_cnt} historical session records.")
                    st.rerun()

    # Construct dynamically updated AppConfig
    updated_config = config.with_overrides(
        vision_overrides={
            "min_detection_confidence": float(min_det_conf),
            "track_iou_threshold": float(iou_thresh),
            "track_max_inactive_frames": int(max_inact),
        },
        audio_overrides={
            "window_duration_seconds": float(audio_win),
            "rms_activity_threshold": float(rms_th),
        },
        attendance_overrides={
            "min_presence_percentage": float(min_pct),
            "min_presence_duration_seconds": float(min_dur),
            "max_disappearance_seconds": float(max_disap),
        },
        fusion_overrides={
            "weight_visual_presence": float(w_v),
            "weight_audio_activity": float(w_a),
            "weight_movement": float(w_m),
        },
    )

    return updated_config
