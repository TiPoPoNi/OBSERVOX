"""OBSERVOX Professional Design System.

Centralized design tokens, CSS injection, responsive styling,
and reusable UI component renderers adhering to WCAG AA accessibility standards.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
import streamlit as st


# ==============================================================================
# 1. DESIGN TOKENS
# ==============================================================================

# Core Brand & Slate Palette
COLOR_PRIMARY = "#2563eb"       # Blue 600 - Primary brand / active controls
COLOR_PRIMARY_HOVER = "#1d4ed8" # Blue 700 - Hover state
COLOR_PRIMARY_LIGHT = "#eff6ff" # Blue 50 - Active subtle backgrounds
COLOR_PRIMARY_BORDER = "#bfdbfe"# Blue 200 - Accent borders

# Neutral Scale (Slate)
COLOR_TEXT_PRIMARY = "#0f172a"  # Slate 900 - Headings & high-contrast body
COLOR_TEXT_SECONDARY = "#334155"# Slate 700 - Standard body text
COLOR_TEXT_MUTED = "#64748b"    # Slate 500 - Captions, subtitles, secondary metadata
COLOR_TEXT_TERTIARY = "#94a3b8" # Slate 400 - Watermarks, disabled indicators

COLOR_BG_CANVAS = "#f8fafc"     # Slate 50 - Page canvas
COLOR_BG_CARD = "#ffffff"       # Pure white - Card surfaces
COLOR_BG_MUTED = "#f1f5f9"      # Slate 100 - Subdued containers & chips
COLOR_BORDER_SUBTLE = "#e2e8f0" # Slate 200 - Standard card/table borders
COLOR_BORDER_STRONG = "#cbd5e1" # Slate 300 - Active input / divider borders

# Semantic Status Tokens (Accessible WCAG AA contrast against light backgrounds)
STATUS_COLORS: Dict[str, Dict[str, str]] = {
    "success": {
        "text": "#065f46",      # Emerald 800
        "bg": "#ecfdf5",        # Emerald 50
        "border": "#a7f3d0",    # Emerald 200
        "accent": "#10b981",    # Emerald 500
    },
    "warning": {
        "text": "#92400e",      # Amber 800
        "bg": "#fffbeb",        # Amber 50
        "border": "#fde68a",    # Amber 200
        "accent": "#f59e0b",    # Amber 500
    },
    "danger": {
        "text": "#991b1b",      # Red 800
        "bg": "#fef2f2",        # Red 50
        "border": "#fecaca",    # Red 200
        "accent": "#ef4444",    # Red 500
    },
    "info": {
        "text": "#1e40af",      # Blue 800
        "bg": "#eff6ff",        # Blue 50
        "border": "#bfdbfe",    # Blue 200
        "accent": "#3b82f6",    # Blue 500
    },
    "neutral": {
        "text": "#334155",      # Slate 700
        "bg": "#f8fafc",        # Slate 50
        "border": "#e2e8f0",    # Slate 200
        "accent": "#64748b",    # Slate 500
    },
}

# Recommendation Priority Mapping
PRIORITY_THEMES: Dict[str, Dict[str, str]] = {
    "Urgent": STATUS_COLORS["danger"],
    "Warning": STATUS_COLORS["warning"],
    "Medium": STATUS_COLORS["info"],
    "Info": STATUS_COLORS["success"],
}

# Typography & Spacing Constants
FONT_FAMILY = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif"
FONT_MONO = "'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, Courier, monospace"
BORDER_RADIUS_SM = "4px"
BORDER_RADIUS_MD = "8px"
BORDER_RADIUS_LG = "12px"
SHADOW_SUBTLE = "0 1px 3px 0 rgba(15, 23, 42, 0.05), 0 1px 2px -1px rgba(15, 23, 42, 0.05)"
SHADOW_MD = "0 4px 6px -1px rgba(15, 23, 42, 0.07), 0 2px 4px -2px rgba(15, 23, 42, 0.05)"


# ==============================================================================
# 2. GLOBAL CSS INJECTION
# ==============================================================================

GLOBAL_CSS = f"""
<style>
/* CSS Reset and Typography */
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

html, body, [class*="css"] {{
    font-family: 'Inter', {FONT_FAMILY};
    color: {COLOR_TEXT_PRIMARY};
}}

/* Top navigation and container spacing tightening */
.block-container {{
    padding-top: 1.8rem !important;
    padding-bottom: 2.5rem !important;
    max-width: 1400px !important;
}}

/* Streamlit Metric Customization: tabular numerals & refined padding */
div[data-testid="stMetric"] {{
    background-color: {COLOR_BG_CARD};
    border: 1px solid {COLOR_BORDER_SUBTLE};
    border-radius: {BORDER_RADIUS_MD};
    padding: 0.9rem 1.1rem;
    box-shadow: {SHADOW_SUBTLE};
    transition: transform 0.15s ease, box-shadow 0.15s ease;
}}
div[data-testid="stMetric"]:hover {{
    box-shadow: {SHADOW_MD};
}}
div[data-testid="stMetricLabel"] p {{
    font-size: 0.82rem !important;
    font-weight: 600 !important;
    text-transform: uppercase !important;
    letter-spacing: 0.03em !important;
    color: {COLOR_TEXT_MUTED} !important;
    margin-bottom: 0.2rem !important;
}}
div[data-testid="stMetricValue"] {{
    font-size: 1.65rem !important;
    font-weight: 700 !important;
    color: {COLOR_TEXT_PRIMARY} !important;
    font-variant-numeric: tabular-nums;
}}
div[data-testid="stMetricDelta"] {{
    font-size: 0.8rem !important;
    font-weight: 500 !important;
}}

/* Streamlit Tabs Polish */
.stTabs [data-baseweb="tab-list"] {{
    gap: 6px;
    border-bottom: 1px solid {COLOR_BORDER_SUBTLE};
    padding-bottom: 2px;
}}
.stTabs [data-baseweb="tab"] {{
    height: 42px;
    padding: 0 16px;
    font-size: 0.9rem;
    font-weight: 500;
    color: {COLOR_TEXT_MUTED};
    background-color: transparent;
    border-radius: {BORDER_RADIUS_MD} {BORDER_RADIUS_MD} 0 0;
    border: none;
}}
.stTabs [aria-selected="true"] {{
    color: {COLOR_PRIMARY} !important;
    font-weight: 600 !important;
    border-bottom: 2px solid {COLOR_PRIMARY} !important;
}}

/* Button Polish */
div.stButton > button {{
    border-radius: {BORDER_RADIUS_MD};
    font-weight: 500;
    font-size: 0.88rem;
    padding: 0.5rem 1rem;
    transition: all 0.15s ease-in-out;
}}

/* Form inputs & selectboxes */
div[data-baseweb="select"] > div {{
    border-radius: {BORDER_RADIUS_MD} !important;
    border-color: {COLOR_BORDER_SUBTLE} !important;
}}

/* Clean Dataframes */
div[data-testid="stDataFrame"] {{
    border: 1px solid {COLOR_BORDER_SUBTLE};
    border-radius: {BORDER_RADIUS_MD};
    overflow: hidden;
}}

/* Code blocks & tags */
code {{
    font-family: {FONT_MONO} !important;
    background-color: {COLOR_BG_MUTED};
    color: {COLOR_TEXT_SECONDARY};
    padding: 0.15rem 0.35rem;
    border-radius: {BORDER_RADIUS_SM};
    font-size: 0.85em;
}}

/* Custom scrollbars */
::-webkit-scrollbar {{
    width: 6px;
    height: 6px;
}}
::-webkit-scrollbar-thumb {{
    background: {COLOR_BORDER_STRONG};
    border-radius: 9999px;
}}
</style>
"""


def inject_design_system_css() -> None:
    """Inject centralized OBSERVOX CSS design tokens and theme overrides."""
    st.markdown(GLOBAL_CSS, unsafe_allow_html=True)


# ==============================================================================
# 3. REUSABLE UI COMPONENT RENDERERS
# ==============================================================================

def render_status_badge(text: str, status: str = "neutral") -> str:
    """Generate accessible HTML pill status badge.

    Args:
        text: Badge label.
        status: Semantic status key ('success', 'warning', 'danger', 'info', 'neutral').

    Returns:
        HTML string.
    """
    theme = STATUS_COLORS.get(status, STATUS_COLORS["neutral"])
    return (
        f'<span style="display: inline-flex; align-items: center; gap: 4px; '
        f'padding: 3px 9px; font-size: 0.75rem; font-weight: 600; '
        f'color: {theme["text"]}; background-color: {theme["bg"]}; '
        f'border: 1px solid {theme["border"]}; border-radius: 9999px; '
        f'line-height: 1.2; text-transform: uppercase; letter-spacing: 0.03em;">'
        f'{text}</span>'
    )


def render_metric_card(
    title: str,
    value: Any,
    subtitle: Optional[str] = None,
    delta: Optional[str] = None,
    delta_status: str = "neutral",
    badge: Optional[str] = None,
) -> None:
    """Render a sophisticated analytics metric card."""
    theme = STATUS_COLORS.get(delta_status, STATUS_COLORS["neutral"])
    badge_html = f'<div style="margin-left: auto;">{render_status_badge(badge, delta_status)}</div>' if badge else ""
    delta_html = (
        f'<span style="color: {theme["accent"]}; font-weight: 600; font-size: 0.82rem; margin-top: 4px;">{delta}</span>'
        if delta else ""
    )
    subtitle_html = (
        f'<div style="color: {COLOR_TEXT_MUTED}; font-size: 0.78rem; margin-top: 4px;">{subtitle}</div>'
        if subtitle else ""
    )

    card_html = f"""
    <div style="background-color: {COLOR_BG_CARD}; border: 1px solid {COLOR_BORDER_SUBTLE};
                border-radius: {BORDER_RADIUS_MD}; padding: 1.1rem 1.2rem;
                box-shadow: {SHADOW_SUBTLE}; height: 100%; display: flex; flex-direction: column;">
        <div style="display: flex; align-items: center; margin-bottom: 0.4rem;">
            <span style="font-size: 0.78rem; font-weight: 600; text-transform: uppercase;
                         letter-spacing: 0.04em; color: {COLOR_TEXT_MUTED};">{title}</span>
            {badge_html}
        </div>
        <div style="font-size: 1.75rem; font-weight: 700; color: {COLOR_TEXT_PRIMARY};
                    font-variant-numeric: tabular-nums; line-height: 1.15;">
            {value}
        </div>
        {delta_html}
        {subtitle_html}
    </div>
    """
    st.markdown(card_html, unsafe_allow_html=True)


def render_section_heading(
    title: str,
    subtitle: Optional[str] = None,
    badge_text: Optional[str] = None,
    badge_status: str = "neutral",
) -> None:
    """Render a unified professional section heading with optional badge pill."""
    badge_html = f"&nbsp;&nbsp;{render_status_badge(badge_text, badge_status)}" if badge_text else ""
    subtitle_html = f'<p style="margin: 0.25rem 0 1rem 0; font-size: 0.88rem; color: {COLOR_TEXT_MUTED};">{subtitle}</p>' if subtitle else '<div style="margin-bottom: 0.8rem;"></div>'

    html = f"""
    <div style="margin-top: 0.5rem;">
        <div style="display: flex; align-items: center;">
            <h3 style="margin: 0; font-size: 1.35rem; font-weight: 700; color: {COLOR_TEXT_PRIMARY};">
                {title}
            </h3>
            {badge_html}
        </div>
        {subtitle_html}
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)


def render_alert_box(
    title: str,
    message: str,
    level: str = "info",
    icon: Optional[str] = None,
) -> None:
    """Render an accessible, subtle bordered alert card."""
    theme = STATUS_COLORS.get(level, STATUS_COLORS["info"])
    icon_map = {
        "success": "✓",
        "warning": "⚠",
        "danger": "✕",
        "info": "ℹ",
        "neutral": "•",
    }
    icon_symbol = icon or icon_map.get(level, "ℹ")

    alert_html = f"""
    <div style="display: flex; gap: 0.9rem; align-items: flex-start;
                background-color: {theme['bg']}; border-left: 4px solid {theme['accent']};
                border-top: 1px solid {theme['border']}; border-right: 1px solid {theme['border']};
                border-bottom: 1px solid {theme['border']}; border-radius: {BORDER_RADIUS_MD};
                padding: 0.9rem 1.1rem; margin-bottom: 1rem;">
        <div style="color: {theme['accent']}; font-weight: 700; font-size: 1.1rem; line-height: 1.2;">
            {icon_symbol}
        </div>
        <div style="flex: 1;">
            <div style="font-weight: 600; font-size: 0.9rem; color: {theme['text']}; margin-bottom: 0.2rem;">
                {title}
            </div>
            <div style="font-size: 0.85rem; color: {COLOR_TEXT_SECONDARY}; line-height: 1.45;">
                {message}
            </div>
        </div>
    </div>
    """
    st.markdown(alert_html, unsafe_allow_html=True)


def render_empty_state(
    title: str,
    description: str,
    icon: str = "📂",
) -> None:
    """Render a clean, informative empty state container."""
    empty_html = f"""
    <div style="text-align: center; padding: 3rem 1.5rem; background-color: {COLOR_BG_CARD};
                border: 1px dashed {COLOR_BORDER_STRONG}; border-radius: {BORDER_RADIUS_LG};
                margin: 1.2rem 0;">
        <div style="font-size: 2.2rem; margin-bottom: 0.6rem; opacity: 0.85;">{icon}</div>
        <div style="font-weight: 600; font-size: 1.05rem; color: {COLOR_TEXT_PRIMARY}; margin-bottom: 0.3rem;">
            {title}
        </div>
        <div style="font-size: 0.88rem; color: {COLOR_TEXT_MUTED}; max-width: 480px; margin: 0 auto;">
            {description}
        </div>
    </div>
    """
    st.markdown(empty_html, unsafe_allow_html=True)


# ==============================================================================
# 4. PLOTLY THEME CONFIGURATION
# ==============================================================================

def get_themed_plotly_layout(
    title: Optional[str] = None,
    height: int = 320,
    xaxis_title: Optional[str] = None,
    yaxis_title: Optional[str] = None,
    show_legend: bool = True,
) -> Dict[str, Any]:
    """Generate consistent, accessible Plotly chart layout dictionary."""
    return dict(
        title=dict(
            text=f"<b>{title}</b>" if title else None,
            font=dict(family="Inter, -apple-system, sans-serif", size=14, color=COLOR_TEXT_PRIMARY),
            x=0.01,
            xanchor="left",
        ),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=height,
        margin=dict(l=45, r=20, t=45 if title else 25, b=40),
        font=dict(family="Inter, -apple-system, sans-serif", size=11, color=COLOR_TEXT_MUTED),
        xaxis=dict(
            title=dict(text=xaxis_title, font=dict(size=12, color=COLOR_TEXT_MUTED)) if xaxis_title else None,
            gridcolor=COLOR_BORDER_SUBTLE,
            linecolor=COLOR_BORDER_SUBTLE,
            zeroline=False,
            tickfont=dict(size=11, color=COLOR_TEXT_MUTED),
        ),
        yaxis=dict(
            title=dict(text=yaxis_title, font=dict(size=12, color=COLOR_TEXT_MUTED)) if yaxis_title else None,
            gridcolor=COLOR_BORDER_SUBTLE,
            linecolor=COLOR_BORDER_SUBTLE,
            zeroline=False,
            tickfont=dict(size=11, color=COLOR_TEXT_MUTED),
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
            font=dict(size=11, color=COLOR_TEXT_MUTED),
        ) if show_legend else dict(visible=False),
        hoverlabel=dict(
            bgcolor=COLOR_BG_CARD,
            bordercolor=COLOR_BORDER_SUBTLE,
            font=dict(family="Inter, -apple-system, sans-serif", size=11, color=COLOR_TEXT_PRIMARY),
        ),
    )

