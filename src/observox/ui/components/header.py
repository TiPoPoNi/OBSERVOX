"""Header component with centralized design system injection."""

from __future__ import annotations

import streamlit as st
from observox.ui.styles.design_system import inject_design_system_css
from observox.ui.styles.theme import build_brand_header_html


def render_header(demo_mode: bool = False) -> None:
    """Render top application brand banner, operational mode pill, and global CSS."""
    inject_design_system_css()
    st.markdown(build_brand_header_html(demo_mode=demo_mode), unsafe_allow_html=True)
