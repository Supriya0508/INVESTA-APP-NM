"""
Hierarchical Sector -> Companies selection, shared by every page.

Selection is stored in plain session-state keys (not widget keys) so it
persists when the user moves between pages. Widgets are re-seeded from those
keys on every run and write back through callbacks.
"""
import streamlit as st

from utils.constants import SECTOR_COMPANIES, SECTORS

SECTOR = "selected_sector"
COMPANIES = "selected_companies"

_W_SECTOR = "_w_sector"
_W_COMPANIES = "_w_companies"


def init_state():
    st.session_state.setdefault(SECTOR, None)
    st.session_state.setdefault(COMPANIES, [])


def get_selection():
    init_state()
    return st.session_state[SECTOR], list(st.session_state[COMPANIES])


# --------------------------------------------------
# Callbacks
# --------------------------------------------------
def _on_sector_change():
    # Companies belong to a sector, so a new sector starts a new company choice
    st.session_state[SECTOR] = st.session_state[_W_SECTOR]
    st.session_state[COMPANIES] = []


def _on_companies_change():
    st.session_state[COMPANIES] = list(st.session_state[_W_COMPANIES])


# --------------------------------------------------
# UI
# --------------------------------------------------
def options_panel():
    """Bordered option panel at the top of a page. Use as `with options_panel():`."""
    panel = st.container(border=True, key="options_panel")
    panel.markdown("**⚙️ Options**")
    return panel


def selection_row():
    """Sector selectbox followed by a multiselect of that sector's companies."""
    init_state()
    sector = st.session_state[SECTOR]
    sector_companies = list(SECTOR_COMPANIES[sector]) if sector else []

    st.session_state[_W_SECTOR] = sector
    st.session_state[_W_COMPANIES] = [c for c in st.session_state[COMPANIES] if c in sector_companies]

    col_sector, col_company = st.columns([1, 2])

    with col_sector:
        st.selectbox(
            "1. Sector",
            options=SECTORS,
            index=None,
            key=_W_SECTOR,
            on_change=_on_sector_change,
            placeholder="Select a sector",
        )

    with col_company:
        st.multiselect(
            "2. Companies",
            options=sector_companies,
            key=_W_COMPANIES,
            on_change=_on_companies_change,
            disabled=not sector,
            placeholder="Select companies" if sector else "Select a sector first",
        )

    return sector, list(st.session_state[COMPANIES])


def require_selection(sector, companies, minimum=1):
    """Stop the page until a sector and enough companies are selected."""
    if not sector:
        st.info("👆 Select a **sector** in the options panel to continue.")
        st.stop()
    if len(companies) < minimum:
        need = "a **company**" if minimum == 1 else f"at least **{minimum} companies**"
        st.info(f"👆 Select {need} from {sector} in the options panel to continue.")
        st.stop()
