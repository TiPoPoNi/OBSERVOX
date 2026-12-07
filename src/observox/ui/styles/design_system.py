"""OBSERVOX Professional Design System.

Centralized design tokens, Light & Dark theme support, CSS injection,
responsive layouts, and reusable UI component renderers adhering to WCAG AA standards.
"""

from __future__ import annotations

from typing import Any, Dict, Optional
import streamlit as st


# ==============================================================================
# 1. DESIGN TOKENS (LIGHT & DARK PALETTES)
# ==============================================================================

COLOR_PRIMARY = "#2563eb"
COLOR_PRIMARY_HOVER = "#1d4ed8"
COLOR_PRIMARY_LIGHT = "#eff6ff"
COLOR_PRIMARY_BORDER = "#bfdbfe"

# Light Palette Defaults (exported for backward compatibility)
COLOR_TEXT_PRIMARY = "#0f172a"
COLOR_TEXT_SECONDARY = "#334155"
COLOR_TEXT_MUTED = "#64748b"
COLOR_TEXT_TERTIARY = "#94a3b8"

COLOR_BG_CANVAS = "#f8fafc"
COLOR_BG_CARD = "#ffffff"
COLOR_BG_MUTED = "#f1f5f9"
COLOR_BORDER_SUBTLE = "#e2e8f0"
COLOR_BORDER_STRONG = "#cbd5e1"

THEMES: Dict[str, Dict[str, str]] = {
    "light": {
        "bg_canvas": "#f8fafc",
        "bg_sidebar": "#ffffff",
        "bg_card": "#ffffff",
        "bg_muted": "#f1f5f9",
        "text_primary": "#0f172a",
        "text_secondary": "#334155",
        "text_muted": "#64748b",
        "border_subtle": "#e2e8f0",
        "border_strong": "#cbd5e1",
        "chart_grid": "#e2e8f0",
        "chart_font": "#475569",
        "shadow_subtle": "0 1px 3px 0 rgba(15, 23, 42, 0.06), 0 1px 2px -1px rgba(15, 23, 42, 0.04)",
    },
    "dark": {
        "bg_canvas": "#0b1120",
        "bg_sidebar": "#111827",
        "bg_card": "#111827",
        "bg_muted": "#1e293b",
        "text_primary": "#f8fafc",
        "text_secondary": "#e2e8f0",
        "text_muted": "#94a3b8",
        "border_subtle": "#1e293b",
        "border_strong": "#334155",
        "chart_grid": "#1e293b",
        "chart_font": "#cbd5e1",
        "shadow_subtle": "0 1px 3px 0 rgba(0, 0, 0, 0.4)",
    },
}

STATUS_COLORS: Dict[str, Dict[str, str]] = {
    "success": {
        "text": "#065f46",
        "bg": "#ecfdf5",
        "border": "#a7f3d0",
        "accent": "#10b981",
    },
    "warning": {
        "text": "#92400e",
        "bg": "#fffbeb",
        "border": "#fde68a",
        "accent": "#f59e0b",
    },
    "danger": {
        "text": "#991b1b",
        "bg": "#fef2f2",
        "border": "#fecaca",
        "accent": "#ef4444",
    },
    "info": {
        "text": "#1e40af",
        "bg": "#eff6ff",
        "border": "#bfdbfe",
        "accent": "#3b82f6",
    },
    "neutral": {
        "text": "#334155",
        "bg": "#f8fafc",
        "border": "#e2e8f0",
        "accent": "#64748b",
    },
}

PRIORITY_THEMES: Dict[str, Dict[str, str]] = {
    "Urgent": STATUS_COLORS["danger"],
    "Warning": STATUS_COLORS["warning"],
    "Medium": STATUS_COLORS["info"],
    "Info": STATUS_COLORS["success"],
}

FONT_FAMILY = (
    "Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif"
)
FONT_MONO = "'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, Courier, monospace"
BORDER_RADIUS_SM = "4px"
BORDER_RADIUS_MD = "8px"
BORDER_RADIUS_LG = "12px"


def get_active_theme_name() -> str:
    """Return active UI theme name ('light' or 'dark')."""
    try:
        t = str(st.session_state.get("ui_theme", "light")).lower()
        return t if t in THEMES else "light"
    except Exception:
        return "light"


def get_theme_tokens(theme_name: Optional[str] = None) -> Dict[str, str]:
    """Return color tokens for requested or currently active UI theme."""
    name = theme_name or get_active_theme_name()
    return THEMES.get(name, THEMES["light"])


# ==============================================================================
# 2. GLOBAL CSS INJECTION
# ==============================================================================


def build_global_css(theme_name: Optional[str] = None) -> str:
    """Generate scoped CSS design tokens supporting both Light and Dark modes."""
    t = get_theme_tokens(theme_name)
    is_dark = (theme_name or get_active_theme_name()) == "dark"

    app_bg_override = (
        f"""
        [data-testid="stAppViewContainer"] {{
            background-color: {t["bg_canvas"]} !important;
            color: {t["text_primary"]} !important;
        }}
        [data-testid="stSidebar"] {{
            background-color: {t["bg_sidebar"]} !important;
            border-right: 1px solid {t["border_subtle"]} !important;
        }}
        [data-testid="stSidebar"] p, [data-testid="stSidebar"] label {{
            color: {t["text_primary"]} !important;
        }}
        [data-testid="stHeader"] {{
            background-color: transparent !important;
        }}
        [data-baseweb="select"] > div, input, textarea {{
            background-color: {t["bg_muted"]} !important;
            color: {t["text_primary"]} !important;
            border-color: {t["border_strong"]} !important;
        }}
        [data-baseweb="select"] span, [data-baseweb="select"] div {{
            color: {t["text_primary"]} !important;
        }}
        [data-baseweb="select"] svg {{
            fill: {t["text_primary"]} !important;
            color: {t["text_primary"]} !important;
        }}
        [data-testid="stDataFrame"], [data-testid="stTable"] {{
            background-color: {t["bg_card"]} !important;
            color: {t["text_primary"]} !important;
        }}
        """
        if is_dark
        else f"""
        [data-testid="stAppViewContainer"] {{
            background-color: {t["bg_canvas"]} !important;
            color: {t["text_primary"]} !important;
        }}
        [data-testid="stSidebar"] {{
            background-color: {t["bg_sidebar"]} !important;
            border-right: 1px solid {t["border_subtle"]} !important;
        }}
        """
    )

    return f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

html, body, [class*="css"] {{
    font-family: {FONT_FAMILY};
    color: {t["text_primary"]};
}}

{app_bg_override}

.block-container {{
    padding-top: 1.5rem !important;
    padding-bottom: 2.5rem !important;
    max-width: 1420px !important;
}}

/* Refined KPI Cards */
div[data-testid="stMetric"] {{
    background-color: {t["bg_card"]};
    border: 1px solid {t["border_subtle"]};
    border-radius: {BORDER_RADIUS_MD};
    padding: 0.9rem 1.1rem;
    box-shadow: {t["shadow_subtle"]};
}}
div[data-testid="stMetricLabel"] p {{
    font-size: 0.78rem !important;
    font-weight: 600 !important;
    text-transform: uppercase !important;
    letter-spacing: 0.04em !important;
    color: {t["text_muted"]} !important;
    margin-bottom: 0.25rem !important;
}}
div[data-testid="stMetricValue"] {{
    font-size: 1.6rem !important;
    font-weight: 700 !important;
    color: {t["text_primary"]} !important;
    font-variant-numeric: tabular-nums;
}}
div[data-testid="stMetricDelta"] {{
    font-size: 0.8rem !important;
    font-weight: 500 !important;
}}

/* Tabs Polish */
.stTabs [data-baseweb="tab-list"] {{
    gap: 6px;
    border-bottom: 1px solid {t["border_subtle"]};
    padding-bottom: 2px;
}}
.stTabs [data-baseweb="tab"] {{
    height: 40px;
    padding: 0 14px;
    font-size: 0.88rem;
    font-weight: 500;
    color: {t["text_muted"]};
    background-color: transparent;
    border-radius: {BORDER_RADIUS_MD} {BORDER_RADIUS_MD} 0 0;
}}
.stTabs [aria-selected="true"] {{
    color: {COLOR_PRIMARY} !important;
    font-weight: 600 !important;
    border-bottom: 2px solid {COLOR_PRIMARY} !important;
}}

/* Sidebar navigation radio polish */
div[data-testid="stSidebar"] div[role="radiogroup"] label {{
    padding: 0.35rem 0.5rem;
    border-radius: 6px;
    transition: background-color 0.12s ease;
}}
div[data-testid="stSidebar"] div[role="radiogroup"] label:hover {{
    background-color: {t["bg_muted"]};
}}

/* Buttons */
div.stButton > button {{
    border-radius: {BORDER_RADIUS_MD};
    font-weight: 500;
    font-size: 0.86rem;
    padding: 0.45rem 0.95rem;
}}
div.stButton > button[kind="secondary"] {{
    background-color: {t["bg_card"]} !important;
    color: {t["text_primary"]} !important;
    border: 1px solid {t["border_strong"]} !important;
}}
div.stButton > button[kind="secondary"]:hover {{
    background-color: {t["bg_muted"]} !important;
    border-color: {COLOR_PRIMARY} !important;
}}

/* Dataframes & Inputs */
div[data-testid="stDataFrame"] {{
    border: 1px solid {t["border_subtle"]};
    border-radius: {BORDER_RADIUS_MD};
    overflow: hidden;
}}

code {{
    font-family: {FONT_MONO} !important;
    background-color: {t["bg_muted"]};
    color: {t["text_secondary"]};
    padding: 0.15rem 0.35rem;
    border-radius: {BORDER_RADIUS_SM};
    font-size: 0.85em;
}}

/* Headings color sync across Light & Dark mode */
h1, h2, h3, h4, h5, h6,
[data-testid="stMarkdownContainer"] h1,
[data-testid="stMarkdownContainer"] h2,
[data-testid="stMarkdownContainer"] h3,
[data-testid="stMarkdownContainer"] h4,
[data-testid="stMarkdownContainer"] h5,
[data-testid="stMarkdownContainer"] h6,
[data-testid="stHeading"] *,
p, label {{
    color: {t["text_primary"]};
}}
.observox-muted {{
    color: {t["text_muted"]} !important;
}}
</style>
"""


def inject_design_system_css() -> None:
    """Inject centralized OBSERVOX CSS design tokens and theme overrides."""
    st.markdown(build_global_css(), unsafe_allow_html=True)


# ==============================================================================
# 3. REUSABLE UI COMPONENT RENDERERS
# ==============================================================================


def render_status_badge(text: str, status: str = "neutral") -> str:
    """Generate accessible HTML pill status badge."""
    theme = STATUS_COLORS.get(status, STATUS_COLORS["neutral"])
    return (
        f'<span style="display: inline-flex; align-items: center; gap: 4px; '
        f"padding: 3px 9px; font-size: 0.72rem; font-weight: 600; "
        f"color: {theme['text']}; background-color: {theme['bg']}; "
        f"border: 1px solid {theme['border']}; border-radius: 9999px; "
        f'line-height: 1.2; text-transform: uppercase; letter-spacing: 0.03em;">'
        f"{text}</span>"
    )


def render_metric_card(
    title: str,
    value: Any,
    subtitle: Optional[str] = None,
    delta: Optional[str] = None,
    delta_status: str = "neutral",
    badge: Optional[str] = None,
) -> None:
    """Render a clean analytics metric card honoring active Light/Dark theme."""
    t = get_theme_tokens()
    theme = STATUS_COLORS.get(delta_status, STATUS_COLORS["neutral"])
    badge_html = (
        f'<div style="margin-left: auto;">{render_status_badge(badge, delta_status)}</div>' if badge else ""
    )
    delta_html = (
        f'<span style="color: {theme["accent"]}; font-weight: 600; font-size: 0.82rem; margin-top: 4px;">{delta}</span>'
        if delta
        else ""
    )
    subtitle_html = (
        f'<div style="color: {t["text_muted"]}; font-size: 0.78rem; margin-top: 4px;">{subtitle}</div>'
        if subtitle
        else ""
    )

    card_html = f"""
    <div style="background-color: {t["bg_card"]}; border: 1px solid {t["border_subtle"]};
                border-radius: {BORDER_RADIUS_MD}; padding: 1.05rem 1.2rem;
                box-shadow: {t["shadow_subtle"]}; height: 100%; display: flex; flex-direction: column;">
        <div style="display: flex; align-items: center; margin-bottom: 0.4rem;">
            <span style="font-size: 0.76rem; font-weight: 600; text-transform: uppercase;
                         letter-spacing: 0.04em; color: {t["text_muted"]};">{title}</span>
            {badge_html}
        </div>
        <div style="font-size: 1.65rem; font-weight: 700; color: {t["text_primary"]};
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
    t = get_theme_tokens()
    badge_html = f"&nbsp;&nbsp;{render_status_badge(badge_text, badge_status)}" if badge_text else ""
    subtitle_html = (
        f'<p style="margin: 0.25rem 0 0.9rem 0; font-size: 0.88rem; color: {t["text_muted"]};">{subtitle}</p>'
        if subtitle
        else '<div style="margin-bottom: 0.8rem;"></div>'
    )

    html = f"""
    <div style="margin-top: 0.25rem;">
        <div style="display: flex; align-items: center; flex-wrap: wrap; gap: 6px;">
            <h3 style="margin: 0; font-size: 1.35rem; font-weight: 700; color: {t["text_primary"]};">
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
    <div style="display: flex; gap: 0.85rem; align-items: flex-start;
                background-color: {theme["bg"]}; border-left: 4px solid {theme["accent"]};
                border-top: 1px solid {theme["border"]}; border-right: 1px solid {theme["border"]};
                border-bottom: 1px solid {theme["border"]}; border-radius: {BORDER_RADIUS_MD};
                padding: 0.85rem 1.05rem; margin-bottom: 0.9rem;">
        <div style="color: {theme["accent"]}; font-weight: 700; font-size: 1.05rem; line-height: 1.2;">
            {icon_symbol}
        </div>
        <div style="flex: 1;">
            <div style="font-weight: 600; font-size: 0.88rem; color: {theme["text"]}; margin-bottom: 0.2rem;">
                {title}
            </div>
            <div style="font-size: 0.84rem; color: #334155; line-height: 1.45;">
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
    t = get_theme_tokens()
    empty_html = f"""
    <div style="text-align: center; padding: 2.5rem 1.5rem; background-color: {t["bg_card"]};
                border: 1px dashed {t["border_strong"]}; border-radius: {BORDER_RADIUS_LG};
                margin: 1rem 0;">
        <div style="font-size: 2rem; margin-bottom: 0.5rem; opacity: 0.9;">{icon}</div>
        <div style="font-weight: 600; font-size: 1.02rem; color: {t["text_primary"]}; margin-bottom: 0.3rem;">
            {title}
        </div>
        <div style="font-size: 0.86rem; color: {t["text_muted"]}; max-width: 500px; margin: 0 auto;">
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
    """Generate consistent, accessible Plotly chart layout dictionary honoring Light/Dark mode."""
    t = get_theme_tokens()
    return dict(
        title=dict(
            text=f"<b>{title}</b>" if title else None,
            font=dict(family="Inter, -apple-system, sans-serif", size=14, color=t["text_primary"]),
            x=0.01,
            xanchor="left",
        ),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=height,
        margin=dict(l=48, r=20, t=48 if title else 25, b=42),
        font=dict(family="Inter, -apple-system, sans-serif", size=11, color=t["chart_font"]),
        xaxis=dict(
            title=dict(text=xaxis_title, font=dict(size=12, color=t["text_muted"])) if xaxis_title else None,
            gridcolor=t["chart_grid"],
            linecolor=t["chart_grid"],
            zeroline=False,
            tickfont=dict(size=11, color=t["text_muted"]),
        ),
        yaxis=dict(
            title=dict(text=yaxis_title, font=dict(size=12, color=t["text_muted"])) if yaxis_title else None,
            gridcolor=t["chart_grid"],
            linecolor=t["chart_grid"],
            zeroline=False,
            tickfont=dict(size=11, color=t["text_muted"]),
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
            font=dict(size=11, color=t["chart_font"]),
        )
        if show_legend
        else dict(visible=False),
        hoverlabel=dict(
            bgcolor=t["bg_card"],
            bordercolor=t["border_subtle"],
            font=dict(family="Inter, -apple-system, sans-serif", size=11, color=t["text_primary"]),
        ),
    )
