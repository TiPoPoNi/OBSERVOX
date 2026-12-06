"""Theme definitions and badge styling utilities.

Provides backward compatibility while delegating to the unified design_system module.
"""

from __future__ import annotations

from observox.ui.styles.design_system import (
    COLOR_BG_CARD,
    COLOR_BORDER_SUBTLE,
    COLOR_PRIMARY,
    COLOR_TEXT_MUTED,
    COLOR_TEXT_PRIMARY,
    STATUS_COLORS,
    inject_design_system_css,
    render_alert_box,
    render_empty_state,
    render_metric_card,
    render_section_heading,
    render_status_badge,
)

PRIORITY_COLORS = {
    "Urgent": ("#ef4444", "#fef2f2"),
    "Warning": ("#f59e0b", "#fffbeb"),
    "Medium": ("#2563eb", "#eff6ff"),
    "Info": ("#10b981", "#ecfdf5"),
}

BRAND_HEADER_HTML = f"""
<div style="padding: 1.1rem 1.4rem; background-color: #ffffff; border-left: 5px solid {COLOR_PRIMARY};
            border-radius: 8px; margin-bottom: 1.2rem; border-top: 1px solid {COLOR_BORDER_SUBTLE};
            border-right: 1px solid {COLOR_BORDER_SUBTLE}; border-bottom: 1px solid {COLOR_BORDER_SUBTLE};
            box-shadow: 0 1px 3px 0 rgba(15, 23, 42, 0.05);">
    <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 0.8rem;">
        <div>
            <div style="display: flex; align-items: center; gap: 8px;">
                <span style="font-size: 1.4rem;">🎓</span>
                <h2 style="margin: 0; font-size: 1.55rem; color: {COLOR_TEXT_PRIMARY}; font-weight: 700; letter-spacing: -0.01em;">
                    OBSERVOX Intelligence Platform
                </h2>
            </div>
            <p style="margin: 0.3rem 0 0 0; font-size: 0.88rem; color: {COLOR_TEXT_MUTED};">
                Multimodal attendance verification, physical activity indicators, and explainable pedagogical decision support.
            </p>
        </div>
        <div style="display: flex; gap: 6px; align-items: center; flex-wrap: wrap;">
            <span style="background-color: #ecfdf5; color: #065f46; font-weight: 600; font-size: 0.78rem;
                         padding: 0.35rem 0.65rem; border-radius: 9999px; border: 1px solid #a7f3d0;">
                🔒 100% Local & Privacy-Preserving
            </span>
            <span style="background-color: #eff6ff; color: #1e40af; font-weight: 600; font-size: 0.78rem;
                         padding: 0.35rem 0.65rem; border-radius: 9999px; border: 1px solid #bfdbfe;">
                ⚡ Local Inference Engine
            </span>
        </div>
    </div>
</div>
"""
