import streamlit as st

import utils.plotting  # noqa: F401  registers the INVESTA chart template before any page draws a chart
from utils.theme import apply_theme, sidebar_brand

# ==================================================
# =============== PAGE CONFIG ======================
# ==================================================
st.set_page_config(
    page_title="INVESTA | Think · Analyse · Invest",
    page_icon="assets/investa_mark.png",
    layout="wide"
)

st.logo("assets/investa_logo.png", size="large", icon_image="assets/investa_mark.png")

# Colours live in .streamlit/config.toml; this adds the INVESTA cards, navigation and finishing touches
apply_theme()

# ==================================================
# =============== NAVIGATION (LEFT) ================
# ==================================================
# Flat list of modules. The objective grouping is shown on the Home page only.
pg = st.navigation(
    [
        st.Page("views/0_Home.py", title="Home", icon=":material/home:", default=True),
        st.Page("views/5_Fundamental_Analysis.py", title="Fundamental Analysis", icon=":material/bar_chart:"),
        st.Page("views/2_Portfolio_Optimisation.py", title="Portfolio and Asset Allocation",
                icon=":material/pie_chart:"),
        st.Page("views/6_Technical_Analysis.py", title="Technical Analysis", icon=":material/candlestick_chart:"),
        st.Page("views/1_Algorithmic_Trading.py", title="Algo Trading", icon=":material/code:"),
        st.Page("views/4_GARCH_Volatility.py", title="GARCH Volatility", icon=":material/hub:"),
        st.Page("views/3_VAR_VECM.py", title="VAR / VECM", icon=":material/stacks:"),
    ],
    position="sidebar",
)

sidebar_brand()

pg.run()
