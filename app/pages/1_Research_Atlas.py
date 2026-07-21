from __future__ import annotations

# ruff: noqa: E402 -- Streamlit can omit the repository root when loading a page.

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st

from app.research_views import render_research_atlas_page
from app.ui_components import DESIGN_CSS
from mhd_saucer.research_frontier import load_research_frontier


@st.cache_resource(show_spinner="Validating bundled research frontier...")
def cached_research_frontier():
    return load_research_frontier()


st.set_page_config(
    page_title="Research Atlas | MHD Saucer Prototype Designer",
    page_icon="🧪",
    layout="wide",
)
st.markdown(DESIGN_CSS, unsafe_allow_html=True)

try:
    research_frontier = cached_research_frontier()
except Exception as exc:
    st.error(
        "The bundled research frontier failed validation. Research views are disabled."
    )
    st.caption(f"{type(exc).__name__}: {exc}")
    st.stop()

render_research_atlas_page(research_frontier)
