"""
INVESTA look and feel: deep navy-violet glass cards with violet / cyan accents, taken from
the INVESTA logo and the reference screens. Base colours come from .streamlit/config.toml;
this file adds the card, sidebar, navigation, button and tab styling, the Home hero and the
NMIMS card in the sidebar. Text uses Streamlit's default font.
"""
import base64
from functools import lru_cache
from pathlib import Path

import streamlit as st

VIOLET = "#8B5CF6"
VIOLET_DEEP = "#7C3AED"
ORCHID = "#A855F7"
CYAN = "#22D3EE"
TEXT = "#ECE9F8"
MUTED = "#B9B3D6"

_CARD_COUNTER = "_investa_card_counter"


@lru_cache(maxsize=None)
def _b64(path):
    return base64.b64encode(Path(path).read_bytes()).decode()


def _svg_uri(svg):
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


# Glowing wave for the bottom of the sidebar and the hero
_WAVE_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 220" preserveAspectRatio="none">
<defs><linearGradient id="g" x1="0" x2="1"><stop offset="0" stop-color="#7C3AED"/><stop offset=".55" stop-color="#C084FC"/>
<stop offset="1" stop-color="#22D3EE"/></linearGradient></defs>
<g fill="none" stroke="url(#g)" stroke-width="1.2" opacity=".55">
<path d="M0 150 C60 60 120 40 170 110 S280 200 400 90"/><path d="M0 160 C60 75 125 55 172 120 S285 205 400 100"/>
<path d="M0 170 C62 90 128 70 175 130 S290 210 400 112"/><path d="M0 182 C64 105 132 86 178 142 S295 214 400 125"/>
<path d="M0 194 C66 120 136 102 182 154 S300 218 400 140"/><path d="M0 206 C68 136 140 118 186 166 S305 220 400 156"/>
</g><path d="M0 220 L0 186 C66 120 136 102 182 154 S300 218 400 140 L400 220 Z" fill="url(#g)" opacity=".10"/></svg>"""

# Candlesticks on a glass panel for the hero
_HERO_ART = """<svg viewBox="0 0 420 230" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
<defs>
 <linearGradient id="glass" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#2B1F6B" stop-opacity=".85"/>
  <stop offset="1" stop-color="#0E0A2A" stop-opacity=".6"/></linearGradient>
 <linearGradient id="edge" x1="0" x2="1"><stop offset="0" stop-color="#A78BFA"/><stop offset="1" stop-color="#22D3EE"/></linearGradient>
 <linearGradient id="trend" x1="0" x2="1"><stop offset="0" stop-color="#C084FC"/><stop offset="1" stop-color="#34D399"/></linearGradient>
</defs>
<g transform="skewY(-6) translate(0 30)">
 <rect x="40" y="10" width="350" height="170" rx="16" fill="url(#glass)" stroke="url(#edge)" stroke-width="1.5"/>
 <g stroke="rgba(255,255,255,.08)"><line x1="56" y1="60" x2="374" y2="60"/><line x1="56" y1="100" x2="374" y2="100"/>
  <line x1="56" y1="140" x2="374" y2="140"/></g>
 <g stroke-width="1.6">
  <line x1="78" y1="122" x2="78" y2="160" stroke="#F472B6"/><rect x="72" y="130" width="12" height="22" rx="2" fill="#F472B6"/>
  <line x1="104" y1="110" x2="104" y2="150" stroke="#34D399"/><rect x="98" y="118" width="12" height="24" rx="2" fill="#34D399"/>
  <line x1="130" y1="116" x2="130" y2="150" stroke="#F472B6"/><rect x="124" y="122" width="12" height="18" rx="2" fill="#F472B6"/>
  <line x1="156" y1="94" x2="156" y2="138" stroke="#34D399"/><rect x="150" y="102" width="12" height="28" rx="2" fill="#34D399"/>
  <line x1="182" y1="88" x2="182" y2="124" stroke="#34D399"/><rect x="176" y="94" width="12" height="22" rx="2" fill="#34D399"/>
  <line x1="208" y1="92" x2="208" y2="126" stroke="#F472B6"/><rect x="202" y="98" width="12" height="18" rx="2" fill="#F472B6"/>
  <line x1="234" y1="70" x2="234" y2="114" stroke="#34D399"/><rect x="228" y="78" width="12" height="28" rx="2" fill="#34D399"/>
  <line x1="260" y1="62" x2="260" y2="100" stroke="#34D399"/><rect x="254" y="68" width="12" height="24" rx="2" fill="#34D399"/>
  <line x1="286" y1="66" x2="286" y2="98" stroke="#F472B6"/><rect x="280" y="72" width="12" height="16" rx="2" fill="#F472B6"/>
  <line x1="312" y1="44" x2="312" y2="86" stroke="#34D399"/><rect x="306" y="52" width="12" height="26" rx="2" fill="#34D399"/>
  <line x1="338" y1="30" x2="338" y2="72" stroke="#34D399"/><rect x="332" y="36" width="12" height="28" rx="2" fill="#34D399"/>
 </g>
 <polyline fill="none" stroke="url(#trend)" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"
   points="64,150 104,132 130,134 156,116 182,104 208,108 234,90 260,80 286,82 312,62 352,38"/>
 <circle cx="352" cy="38" r="5" fill="#FFFFFF"/>
</g></svg>"""


def _css():
    wave = _svg_uri(_WAVE_SVG)
    return f"""
<style>
/* ---------- Page background ---------- */
.stApp {{
    background:
        radial-gradient(1100px 520px at 88% -8%, rgba(139,92,246,.20), transparent 62%),
        radial-gradient(900px 480px at 8% 108%, rgba(34,211,238,.07), transparent 60%),
        #0A0720;
}}
header[data-testid="stHeader"] {{ background: transparent; }}

/* Use the full browser width: trim Streamlit's default side padding in wide mode */
[data-testid="stMainBlockContainer"], .block-container {{
    max-width: 100%;
    padding-left: 1.75rem;
    padding-right: 1.75rem;
    padding-top: 2.5rem;
}}

/* ---------- One type scale for every page ---------- */
[data-testid="stMainBlockContainer"] h1 {{ font-size: 2.2rem !important; }}
[data-testid="stMainBlockContainer"] h2 {{ font-size: 1.65rem !important; }}
[data-testid="stMainBlockContainer"] h3 {{ font-size: 1.4rem !important; }}
[data-testid="stMainBlockContainer"] h4 {{ font-size: 1.2rem !important; }}
[data-testid="stMainBlockContainer"] [data-testid="stCaptionContainer"] {{ font-size: .92rem; color: {MUTED}; }}
[data-testid="stMainBlockContainer"] h1, [data-testid="stMainBlockContainer"] h2,
[data-testid="stMainBlockContainer"] h3, [data-testid="stMainBlockContainer"] h4 {{ color: #FFFFFF; }}

/* Page titles: violet → cyan underline */
[data-testid="stMainBlockContainer"] h1 {{
    display: inline-block;
    padding-bottom: .4rem;
    border-bottom: 3px solid transparent;
    border-image: linear-gradient(90deg, {VIOLET}, {CYAN}) 1;
}}

/* ---------- Metric cards: label +2pt, value unchanged, delta +1pt over Streamlit's defaults ---------- */
[data-testid="stMetricLabel"] p {{ font-size: 1.05rem !important; color: {MUTED}; }}
[data-testid="stMetricValue"] {{ font-size: 1.75rem !important; color: #FFFFFF; font-weight: 700; }}
[data-testid="stMetricDelta"] {{
    font-size: .95rem !important;
    background: rgba(255,255,255,.06);
    border-radius: 999px;
    padding: 1px 10px;
    width: fit-content;
}}
[data-testid="stMetricDelta"] div {{ font-size: .95rem !important; }}

/* ---------- Glass cards (bordered containers, options panel, objective tiles) ---------- */
[class*="st-key-card"], [class*="st-key-options_panel"], [class*="st-key-tech_head"] {{
    background: linear-gradient(145deg, rgba(46,32,108,.55) 0%, rgba(16,11,44,.88) 100%) !important;
    border: 1px solid rgba(139,92,246,.30) !important;
    border-radius: 16px !important;
    box-shadow: 0 10px 30px rgba(0,0,0,.35), inset 0 1px 0 rgba(255,255,255,.05);
}}
[class*="st-key-options_panel"] {{
    border: 1px solid rgba(167,139,250,.55) !important;
    box-shadow: 0 0 0 1px rgba(139,92,246,.12), 0 12px 34px rgba(124,58,237,.22) !important;
}}

/* Objective tiles on Home: one accent per objective, like the module tiles in the reference */
[class*="st-key-objcard"] {{
    border-radius: 18px !important;
    border: 1px solid rgba(255,255,255,.10) !important;
    box-shadow: 0 12px 30px rgba(0,0,0,.35);
    transition: transform .15s ease, box-shadow .15s ease;
}}
[class*="st-key-objcard"]:hover {{ transform: translateY(-2px); box-shadow: 0 16px 36px rgba(124,58,237,.30); }}
.st-key-objcard_explore_stocks {{ background: linear-gradient(145deg, rgba(124,58,237,.42), rgba(20,14,52,.92)) !important; }}
.st-key-objcard_investment_planning {{ background: linear-gradient(145deg, rgba(13,148,136,.40), rgba(12,22,44,.92)) !important; }}
.st-key-objcard_strategic_trading {{ background: linear-gradient(145deg, rgba(217,119,6,.36), rgba(30,18,30,.92)) !important; }}
.st-key-objcard_market_intelligence {{ background: linear-gradient(145deg, rgba(37,99,235,.40), rgba(12,16,48,.92)) !important; }}

/* ---------- Charts sit on dark glass panels ---------- */
[data-testid="stPlotlyChart"] {{
    background: linear-gradient(160deg, rgba(32,23,78,.70), rgba(13,9,36,.90));
    border: 1px solid rgba(139,92,246,.22);
    border-radius: 14px;
    padding: 8px;
}}

/* ---------- Sidebar ---------- */
section[data-testid="stSidebar"] {{
    background: linear-gradient(180deg, #140D38 0%, #0B0826 100%);
    border-right: 1px solid rgba(139,92,246,.18);
}}
section[data-testid="stSidebar"]::after {{
    content: "";
    position: absolute; left: 0; right: 0; bottom: 0; height: 210px;
    background: url("{wave}") no-repeat bottom / 100% 100%;
    pointer-events: none;
}}
[data-testid="stSidebarHeader"] {{ height: auto; padding-top: .6rem; padding-bottom: .4rem; }}
[data-testid="stSidebarHeader"] [data-testid="stLogo"],
[data-testid="stSidebarHeader"] img {{ height: 3.4rem !important; max-height: none !important; max-width: 100%; }}
[data-testid="stSidebarNavLink"] {{
    border-radius: 12px;
    padding: .5rem .85rem;
    margin: 2px 0;
    height: auto;
}}
[data-testid="stSidebarNavLink"] span {{
    color: {TEXT}; font-size: 1rem;
    white-space: normal; overflow: visible; text-overflow: clip; line-height: 1.3;
}}
[data-testid="stSidebarNavLink"]:hover {{ background: rgba(139,92,246,.16); }}
[data-testid="stSidebarNavLink"][aria-current="page"] {{
    background: linear-gradient(90deg, {VIOLET_DEEP}, {ORCHID});
    box-shadow: 0 6px 20px rgba(139,92,246,.45);
}}
[data-testid="stSidebarNavLink"][aria-current="page"] span {{ color: #FFFFFF; font-weight: 600; }}
.inv-nmims {{ margin: .8rem .2rem .4rem .2rem; }}
.inv-nmims img {{ width: 100%; display: block; }}

/* ---------- Tabs as pills ---------- */
[data-baseweb="tab-list"] {{ gap: 6px; }}
[data-baseweb="tab"] {{
    background: rgba(139,92,246,.10);
    border: 1px solid rgba(139,92,246,.25);
    border-radius: 10px;
    padding: 6px 14px;
}}
[data-baseweb="tab"][aria-selected="true"] {{
    background: linear-gradient(90deg, {VIOLET_DEEP}, {ORCHID});
    border-color: transparent;
}}
[data-baseweb="tab"][aria-selected="true"] p {{ color: #FFFFFF; font-weight: 600; }}
[data-baseweb="tab-highlight"], [data-baseweb="tab-border"] {{ display: none; }}

/* ---------- Buttons ---------- */
.stButton button {{
    border: 1px solid rgba(167,139,250,.55);
    background: rgba(139,92,246,.12);
    border-radius: 12px;
    color: {TEXT};
    transition: all .15s ease;
}}
.stButton button:hover {{
    background: linear-gradient(90deg, {VIOLET_DEEP}, {ORCHID});
    border-color: transparent;
    color: #FFFFFF;
    box-shadow: 0 6px 18px rgba(139,92,246,.40);
}}

/* ---------- Inputs and chips ---------- */
[data-baseweb="select"] > div, [data-baseweb="input"], [data-testid="stDateInputField"] {{
    background: #15103A !important;
    border-color: rgba(139,92,246,.35) !important;
}}
[data-baseweb="tag"] {{
    background: linear-gradient(90deg, #BE185D, #DB2777) !important;
    border-radius: 8px !important;
}}

/* ---------- Expanders, tables, alerts ---------- */
[data-testid="stExpander"] details {{
    background: rgba(26,20,64,.55);
    border: 1px solid rgba(139,92,246,.25);
    border-radius: 14px;
}}
[data-testid="stDataFrame"], [data-testid="stTable"] {{
    border-radius: 12px;
    overflow: hidden;
    border: 1px solid rgba(139,92,246,.22);
}}
[data-testid="stAlert"] > div {{ border-radius: 12px; }}
hr {{ border-color: rgba(139,92,246,.20) !important; }}

/* ---------- Company header (Fundamental Analysis) ---------- */
.inv-co {{ display: flex; align-items: center; gap: 1rem; }}
.inv-badge {{
    flex: 0 0 64px; height: 64px; border-radius: 16px;
    display: flex; align-items: center; justify-content: center;
    font-size: 1.5rem; font-weight: 800; color: #FFFFFF;
    background: linear-gradient(135deg, #DB2777, {VIOLET_DEEP});
    box-shadow: 0 8px 20px rgba(219,39,119,.35);
}}
.inv-co-name {{ font-size: 1.55rem; font-weight: 700; color: #FFFFFF; line-height: 1.2; }}
.inv-co-meta {{ color: {MUTED}; font-size: .95rem; margin-top: .25rem; }}

/* ---------- Home hero ---------- */
.inv-hero {{
    position: relative;
    overflow: hidden;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 2rem;
    min-height: 250px;
    padding: 2rem 2.4rem;
    margin-bottom: 1.2rem;
    border-radius: 20px;
    border: 1px solid rgba(139,92,246,.35);
    background:
        radial-gradient(600px 260px at 78% 30%, rgba(139,92,246,.30), transparent 70%),
        linear-gradient(135deg, #140D3A 0%, #0B0824 100%);
    box-shadow: 0 16px 40px rgba(0,0,0,.45);
}}
.inv-hero::after {{
    content: "";
    position: absolute; left: 0; right: 0; bottom: 0; height: 60%;
    background: url("{wave}") no-repeat bottom / 100% 100%;
    opacity: .9;
    pointer-events: none;
}}
.inv-hero .inv-logo {{ flex: 0 1 560px; max-width: 58%; z-index: 1; }}
.inv-hero .inv-logo img {{ width: 100%; display: block; }}
.inv-hero svg {{ flex: 0 0 380px; z-index: 1; filter: drop-shadow(0 12px 30px rgba(139,92,246,.35)); }}

@media (max-width: 900px) {{
    .inv-hero {{ flex-direction: column; align-items: flex-start; }}
    .inv-hero svg {{ display: none; }}
    .inv-hero .inv-logo {{ max-width: 100%; }}
}}
</style>
"""


def apply_theme():
    st.session_state[_CARD_COUNTER] = 0
    st.markdown(_css(), unsafe_allow_html=True)


def card(parent=None, **kwargs):
    """Bordered glass card. Usage: `with card(): ...` or `with card(col, height=130): ...`."""
    st.session_state[_CARD_COUNTER] = st.session_state.get(_CARD_COUNTER, 0) + 1
    key = kwargs.pop("key", None) or f"card_{st.session_state[_CARD_COUNTER]}"
    return (parent or st).container(border=True, key=key, **kwargs)


def hero():
    """Home page banner with the INVESTA logo and tagline."""
    st.markdown(f"""
<div class="inv-hero">
  <div class="inv-logo"><img src="data:image/png;base64,{_b64('assets/investa_logo.png')}"
       alt="INVESTA – Think | Analyse | Invest"></div>
  {_HERO_ART}
</div>
""", unsafe_allow_html=True)


def sidebar_brand():
    """NMIMS Bengaluru card under the navigation (the wave is drawn by CSS)."""
    st.sidebar.markdown(f"""
<div class="inv-nmims"><img src="data:image/png;base64,{_b64('assets/NMIMS_B.png')}" alt="NMIMS Bengaluru"></div>
""", unsafe_allow_html=True)
