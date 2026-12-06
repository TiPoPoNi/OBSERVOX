"""Header component with centralized design system injection."""

from __future__ import annotations

import streamlit as st
from observox.ui.styles.design_system import inject_design_system_css
from observox.ui.styles.theme import BRAND_HEADER_HTML


def render_header() -> None:
    """Render top application brand banner, security status, and global CSS."""
    inject_design_system_css()
    st.markdown(BRAND_HEADER_HTML, unsafe_allow_html=True)
