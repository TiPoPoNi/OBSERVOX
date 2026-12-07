"""Theme definitions, header builder, and badge styling utilities."""

from __future__ import annotations

from observox.config.settings import APP_VERSION
from observox.ui.styles.design_system import (
    COLOR_BG_CARD,
    COLOR_BORDER_SUBTLE,
    COLOR_PRIMARY,
    COLOR_TEXT_MUTED,
    COLOR_TEXT_PRIMARY,
    STATUS_COLORS,
    get_theme_tokens,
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


def build_brand_header_html(demo_mode: bool = False) -> str:
    """Build top banner honoring active theme and local vs demo operational mode."""
    t = get_theme_tokens()
    mode_badge = (
        '<span style="background-color: #fffbeb; color: #92400e; font-weight: 600; font-size: 0.76rem;'
        ' padding: 0.32rem 0.65rem; border-radius: 9999px; border: 1px solid #fde68a;">'
        "🧪 Public Portfolio Demo Mode (Synthetic Data Only)</span>"
        if demo_mode
        else '<span style="background-color: #ecfdf5; color: #065f46; font-weight: 600; font-size: 0.76rem;'
        ' padding: 0.32rem 0.65rem; border-radius: 9999px; border: 1px solid #a7f3d0;">'
        "🔒 Local-First Edge Processing</span>"
    )
    return f"""
<div style="padding: 1rem 1.35rem; background-color: {t["bg_card"]}; border-left: 5px solid {COLOR_PRIMARY};
            border-radius: 8px; margin-bottom: 1.1rem; border-top: 1px solid {t["border_subtle"]};
            border-right: 1px solid {t["border_subtle"]}; border-bottom: 1px solid {t["border_subtle"]};
            box-shadow: {t["shadow_subtle"]};">
    <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 0.8rem;">
        <div>
            <div style="display: flex; align-items: center; gap: 8px;">
                <span style="font-size: 1.35rem;">🎓</span>
                <h2 style="margin: 0; font-size: 1.45rem; color: {t["text_primary"]}; font-weight: 700; letter-spacing: -0.01em;">
                    OBSERVOX Classroom Intelligence &amp; Attendance Platform
                </h2>
                <span style="background-color: {t["bg_muted"]}; color: {t["text_muted"]}; font-size: 0.72rem;
                             font-weight: 600; padding: 2px 7px; border-radius: 4px; border: 1px solid {t["border_subtle"]};">
                    v{APP_VERSION}
                </span>
            </div>
            <p style="margin: 0.25rem 0 0 0; font-size: 0.86rem; color: {t["text_muted"]};">
                Explainable local-first multimodal activity indicators and teacher-assisted attendance verification.
            </p>
        </div>
        <div style="display: flex; gap: 6px; align-items: center; flex-wrap: wrap;">
            {mode_badge}
            <span style="background-color: #eff6ff; color: #1e40af; font-weight: 600; font-size: 0.76rem;
                         padding: 0.32rem 0.65rem; border-radius: 9999px; border: 1px solid #bfdbfe;">
                ✓ Zero Biometrics
            </span>
        </div>
    </div>
</div>
"""


BRAND_HEADER_HTML = build_brand_header_html(demo_mode=False)

__all__ = [
    "BRAND_HEADER_HTML",
    "COLOR_BG_CARD",
    "COLOR_BORDER_SUBTLE",
    "COLOR_PRIMARY",
    "COLOR_TEXT_MUTED",
    "COLOR_TEXT_PRIMARY",
    "PRIORITY_COLORS",
    "STATUS_COLORS",
    "build_brand_header_html",
    "get_theme_tokens",
    "inject_design_system_css",
    "render_alert_box",
    "render_empty_state",
    "render_metric_card",
    "render_section_heading",
    "render_status_badge",
]
