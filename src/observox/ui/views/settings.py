"""Workspace 9: System Settings, Parameter Validation & Configuration Persistence."""

from __future__ import annotations

import streamlit as st

from observox.config.settings import AppConfig, get_config
from observox.database.repository import DatabaseManager
from observox.ui.styles.design_system import render_section_heading


def render_settings_section(db: DatabaseManager, config: AppConfig) -> AppConfig:
    """Render reactive engine settings, validation, SQLite persistence, and reset-to-defaults."""
    render_section_heading(
        title="Settings & Engine Configuration",
        subtitle="Configure vision, audio, attendance, multimodal weights, and runtime operational profiles.",
        badge_text="Validated Config",
        badge_status="neutral",
    )

    col_s1, col_s2 = st.columns(2)

    with col_s1:
        st.markdown("#### 🎥 Vision & Tracking Controls")
        cam_idx = st.number_input(
            "Default Camera Device Index",
            min_value=0,
            max_value=5,
            value=int(config.vision.camera_index),
            key="set_cam_idx",
        )
        min_det_conf = st.slider(
            "Face Detection Confidence Threshold",
            min_value=0.3,
            max_value=0.95,
            value=float(config.vision.min_detection_confidence),
            step=0.05,
            key="set_det_conf",
        )
        iou_thresh = st.slider(
            "Spatial Track IoU Overlap Threshold",
            min_value=0.1,
            max_value=0.7,
            value=float(config.vision.track_iou_threshold),
            step=0.05,
            key="set_iou",
        )
        max_inact = st.slider(
            "Max Inactive Frames Before Track Timeout",
            min_value=5,
            max_value=60,
            value=int(config.vision.track_max_inactive_frames),
            step=5,
            key="set_inact",
        )

        st.markdown("#### 🎙️ Acoustic Signal Controls")
        sr_options = [16000, 22050, 44100]
        curr_sr = config.audio.sample_rate if config.audio.sample_rate in sr_options else 16000
        target_sr = st.selectbox(
            "Audio Target Sample Rate (Hz)",
            options=sr_options,
            index=sr_options.index(curr_sr),
            key="set_target_sr",
        )
        audio_win = st.slider(
            "Audio Analysis Window Duration (seconds)",
            min_value=1.0,
            max_value=15.0,
            value=float(config.audio.window_duration_seconds),
            step=1.0,
            key="set_aud_win",
        )
        rms_th = st.slider(
            "RMS Energy Activity Threshold",
            min_value=0.005,
            max_value=0.050,
            value=float(config.audio.rms_activity_threshold),
            step=0.005,
            format="%.3f",
            key="set_rms",
        )

    with col_s2:
        st.markdown("#### 📋 Attendance Verification Rules")
        min_pct = st.slider(
            "Minimum Presence Threshold (%)",
            min_value=10.0,
            max_value=100.0,
            value=float(config.attendance.min_presence_percentage),
            step=5.0,
            key="set_min_pct",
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
            "Max Disappearance Tolerance Gap (seconds)",
            min_value=5.0,
            max_value=60.0,
            value=float(config.attendance.max_disappearance_seconds),
            step=5.0,
            key="set_disap",
        )

        st.markdown("#### ⚡ Multimodal Signal Fusion Weights")
        w_v = st.slider(
            "Visual Presence Weight",
            0.0,
            1.0,
            float(config.fusion.weight_visual_presence),
            0.05,
            key="set_w_v",
        )
        w_a = st.slider(
            "Audio Activity Weight", 0.0, 1.0, float(config.fusion.weight_audio_activity), 0.05, key="set_w_a"
        )
        w_m = st.slider(
            "Spatial Motion Weight", 0.0, 1.0, float(config.fusion.weight_movement), 0.05, key="set_w_m"
        )

        total_w = w_v + w_a + w_m
        if total_w > 0:
            st.info(
                f"Effective Normalized Weights: Vision **{w_v / total_w:.2f}** | "
                f"Audio **{w_a / total_w:.2f}** | Motion **{w_m / total_w:.2f}**"
            )
        else:
            st.error("Validation Error: Multimodal weights cannot all be zero.")

        st.markdown("#### 🧪 Demo & Anomaly Strategy")
        anom_opts = ["isolation_forest", "3_sigma_heuristic"]
        curr_anom = config.anomaly_strategy if config.anomaly_strategy in anom_opts else "isolation_forest"
        sel_anom = st.selectbox(
            "Anomaly Detection Strategy",
            options=anom_opts,
            index=anom_opts.index(curr_anom),
            format_func=lambda k: (
                "Isolation Forest (Unsupervised)" if k == "isolation_forest" else "3-Sigma Heuristic"
            ),
            key="set_anom_strategy",
        )
        demo_toggle = st.checkbox(
            "Enable Public Demo Mode (Disables live camera/microphone hardware)",
            value=bool(config.demo_mode),
            key="set_demo_toggle",
        )

    # Construct dynamically updated & validated AppConfig
    updated_config = config.with_overrides(
        vision_overrides={
            "camera_index": int(cam_idx),
            "min_detection_confidence": float(min_det_conf),
            "track_iou_threshold": float(iou_thresh),
            "track_max_inactive_frames": int(max_inact),
        },
        audio_overrides={
            "sample_rate": int(target_sr),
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
        top_level_overrides={
            "demo_mode": bool(demo_toggle),
            "anomaly_strategy": sel_anom,
        },
    )

    val_errors = updated_config.validate()
    if val_errors:
        for err in val_errors:
            st.error(err)

    st.markdown("---")
    b1, b2 = st.columns(2)
    with b1:
        if st.button(
            "💾 Persist Settings to Database",
            type="primary",
            use_container_width=True,
            disabled=bool(val_errors),
            key="btn_save_settings",
        ):
            payload = {
                "vision": {
                    "camera_index": int(cam_idx),
                    "min_detection_confidence": float(min_det_conf),
                    "track_iou_threshold": float(iou_thresh),
                    "track_max_inactive_frames": int(max_inact),
                },
                "audio": {
                    "sample_rate": int(target_sr),
                    "window_duration_seconds": float(audio_win),
                    "rms_activity_threshold": float(rms_th),
                },
                "attendance": {
                    "min_presence_percentage": float(min_pct),
                    "min_presence_duration_seconds": float(min_dur),
                    "max_disappearance_seconds": float(max_disap),
                },
                "fusion": {
                    "weight_visual_presence": float(w_v),
                    "weight_audio_activity": float(w_a),
                    "weight_movement": float(w_m),
                },
                "top_level": {"demo_mode": bool(demo_toggle), "anomaly_strategy": sel_anom},
            }
            db.save_setting("user_overrides", payload)
            db.log_audit_event("settings_updated", "config", "save", details={"demo_mode": bool(demo_toggle)})
            st.success("Configuration saved to local SQLite storage.")
    with b2:
        if st.button("↩️ Reset to Environment Defaults", use_container_width=True, key="btn_reset_settings"):
            db.reset_settings()
            fresh_cfg = get_config(force_reload=True)
            st.session_state["observox_config"] = fresh_cfg
            db.log_audit_event("settings_reset", "config", "reset")
            st.success("Configuration reset to `.env` defaults.")
            st.rerun()

    return updated_config
