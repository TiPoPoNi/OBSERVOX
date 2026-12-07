"""Workspace 10: Privacy Center (Consent, Retention, Synthetic Isolation & Biometric Safeguards)."""

from __future__ import annotations

from typing import Optional
import streamlit as st

from observox.config.settings import AppConfig, get_config
from observox.database.connection import get_connection
from observox.database.repository import DatabaseManager
from observox.privacy.controls import get_privacy_posture_summary
from observox.ui.styles.design_system import (
    get_theme_tokens,
    render_alert_box,
    render_section_heading,
)


def render_privacy_center(db: DatabaseManager, config: Optional[AppConfig] = None) -> AppConfig:
    """Render Privacy Center: guarantees, retention controls, synthetic separation, and deletion tools."""
    cfg = config or get_config()
    t = get_theme_tokens()
    posture = get_privacy_posture_summary(cfg)

    render_section_heading(
        title="Privacy Center & Data Governance",
        subtitle="Audit privacy safeguards, manage local storage retention, and keep synthetic demonstrations isolated from private classroom data.",
        badge_text="Zero Biometrics Stored",
        badge_status="success",
    )

    render_alert_box(
        title="Educational Environment & Ethical Limitations Notice",
        message=posture["appropriate_use_notice"],
        level="info",
        icon="🛡️",
    )

    # 1. Privacy Metrics Strip
    stats = db.count_overview_stats()
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        st.metric("Local Classroom Sessions", stats.get("private_sessions", 0))
    with k2:
        st.metric("Synthetic Demo Sessions", stats.get("demo_sessions", 0))
    with k3:
        st.metric("Retention Limit", f"{cfg.privacy.data_retention_days} Days")
    with k4:
        st.metric("Biometric Embeddings", "0 (Prohibited)")

    st.markdown("<div style='margin-top: 1rem;'></div>", unsafe_allow_html=True)

    c1, c2 = st.columns(2)

    with c1:
        st.markdown("#### 🔒 Technical Privacy Guarantees")
        st.markdown(
            f"""
            <div style="background-color: {t["bg_card"]}; border: 1px solid {t["border_subtle"]};
                        border-radius: 8px; padding: 1.1rem; font-size: 0.87rem; line-height: 1.65;">
                ✓ <strong>Local-First Execution:</strong> Video frames and acoustic streams stay exclusively in RAM on local hardware.<br>
                ✓ <strong>No Facial Embeddings:</strong> Extracts bounding boxes <code>[x, y, w, h]</code> only — zero 128D/512D biometric vectors.<br>
                ✓ <strong>No Voiceprints / ASR:</strong> Audio metrics evaluate RMS energy &amp; ZCR amplitudes without speech-to-text.<br>
                ✓ <strong>Raw Media Disposal:</strong> Uploaded media containers are immediately unlinked after processing.<br>
                ✓ <strong>Epistemic Honesty:</strong> Does not score student emotion, intelligence, or internal attentiveness.
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown("#### ⚖️ Consent & Raw Media Policy Controls")
        req_consent = st.checkbox(
            "Require Explicit Participant Consent Before Capture",
            value=bool(cfg.privacy.require_explicit_consent),
            key="priv_req_consent",
        )
        del_raw = st.checkbox(
            "Immediately Unlink Raw Media After Feature Extraction",
            value=bool(cfg.privacy.delete_raw_media_after_processing),
            key="priv_del_raw",
        )
        retention_days = st.number_input(
            "Auto-Retention Window (Days)",
            min_value=1,
            max_value=365,
            value=int(cfg.privacy.data_retention_days),
            key="priv_ret_days",
        )

    with c2:
        st.markdown("#### 🗄️ Local Storage & Data Deletion Controls")
        db_size_kb = (
            cfg.storage.database_path.stat().st_size / 1024.0 if cfg.storage.database_path.exists() else 0.0
        )
        st.caption(f"SQLite Database Path: `{cfg.storage.database_path}` ({db_size_kb:.1f} KB)")

        # Safe Synthetic Demo Purge
        with st.popover("🧪 Purge All Synthetic Demo Sessions", use_container_width=True):
            st.info(
                "Removes only synthetic sessions tagged `is_demo = 1`, leaving real classroom records untouched."
            )
            confirm_demo_purge = st.checkbox(
                "Confirm removal of synthetic demo sessions", key="chk_purge_demos"
            )
            if st.button(
                "Delete Demo Sessions", type="primary", disabled=not confirm_demo_purge, key="btn_purge_demos"
            ):
                with get_connection(db.db_path) as conn:
                    cur = conn.execute("DELETE FROM sessions WHERE is_demo = 1;")
                    cnt = cur.rowcount
                db.log_audit_event("demo_purge", "session", "purge_demos", details={"deleted_count": cnt})
                st.success(f"Removed {cnt} synthetic demo session(s).")
                st.rerun()

        st.write("")

        # Safe Expired Retention Purge
        with st.popover("🗑️ Purge Expired Historical Sessions", use_container_width=True):
            st.warning(
                f"⚠️ **Irreversible Action** — Permanently deletes all sessions and cascades all records older than **{retention_days} days**."
            )
            confirm_ret_purge = st.checkbox(
                "I understand and confirm irreversible deletion", key="chk_confirm_purge"
            )
            if st.button(
                "Execute Retention Purge",
                type="primary",
                disabled=not confirm_ret_purge,
                key="btn_exec_purge",
            ):
                purged = db.purge_expired_sessions(retention_days=int(retention_days))
                db.log_audit_event(
                    "retention_purge",
                    "session",
                    "purge_expired",
                    details={"retention_days": int(retention_days), "deleted": purged},
                )
                st.success(f"Purged {purged} expired session record(s).")
                st.rerun()

    updated = cfg.with_overrides(
        privacy_overrides={
            "require_explicit_consent": bool(req_consent),
            "delete_raw_media_after_processing": bool(del_raw),
            "data_retention_days": int(retention_days),
        }
    )
    return updated
