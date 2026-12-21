import streamlit as st
import pandas as pd

from utils.constants import OBJECTIVES
from utils.selection import selection_row
from utils.theme import hero, card

# ==================================================
# ================= BRANDING =======================
# ==================================================
# The NMIMS Bengaluru logo now sits in the left panel, under the navigation
hero()

# ==================================================
# ========= STEP 1: SECTOR -> COMPANIES ============
# ==================================================
st.subheader("🎯 Step 1: Select Sector and Companies")
st.caption("Choose a sector first, then the companies in that sector. The selection carries over to every module.")

with st.container(border=True, key="options_panel_home"):
    sector, selected = selection_row()

    if sector and selected:
        st.success(f"✔ {len(selected)} compan{'y' if len(selected) == 1 else 'ies'} selected from {sector}")

st.divider()

# ==================================================
# =============== STEP 2: OBJECTIVE ================
# ==================================================
st.subheader("🧭 Step 2: Choose Objective")
st.caption("You can also open any module directly from the left panel.")

OBJECTIVE_PAGES = {
    "Explore Stocks": [("🏛 Fundamental Analysis", "views/5_Fundamental_Analysis.py", 1)],
    "Investment Planning": [("📈 Portfolio and Asset Allocation", "views/2_Portfolio_Optimisation.py", 2)],
    "Strategic Trading": [
        ("📐 Technical Analysis", "views/6_Technical_Analysis.py", 1),
        ("🤖 Algo Trading", "views/1_Algorithmic_Trading.py", 1),
    ],
    "Market Intelligence": [
        ("🌪 GARCH Volatility", "views/4_GARCH_Volatility.py", 1),
        ("🔗 VAR / VECM", "views/3_VAR_VECM.py", 2),
    ],
}

objectives = list(OBJECTIVES.items())

for row_start in range(0, len(objectives), 2):
    cols = st.columns(2)
    for col, (objective, meta) in zip(cols, objectives[row_start:row_start + 2]):
        card_key = "objcard_" + objective.lower().replace(" ", "_")
        with col.container(border=True, key=card_key):
            st.markdown(f"### {meta['icon']} {objective}")
            st.caption(meta["description"])
            st.markdown("**Module" + ("s" if len(meta["modules"]) > 1 else "") + ":** "
                        + ", ".join(meta["modules"]))

            buttons = OBJECTIVE_PAGES[objective]
            for bcol, (label, page, minimum) in zip(st.columns(len(buttons)), buttons):
                with bcol:
                    if st.button(label, width="stretch", key=f"go_{page}"):
                        if not sector:
                            st.warning("Please select a sector in Step 1.")
                        elif len(selected) < minimum:
                            st.warning(
                                "Please select a company in Step 1."
                                if minimum == 1 else
                                f"Please select at least {minimum} companies in Step 1."
                            )
                        else:
                            st.switch_page(page)

# ==================================================
# ================= FOOTER =========================
# ==================================================
st.markdown("---")

st.subheader("👥 Team – INVESTA")

team_df = pd.DataFrame([
    ["Aparna V Kulkarni", "aparna.kulkarni802@nmims.in"],
    ["Prince Agarwal", "prince.agarwal186@nmims.in"],
    ["Nishtha Kalra", "nishtha.kalra629@nmims.in"],
    ["Srishya Reddy Katanguri", "srishyareddy.katanguri847@nmims.in"],
    ["Supriya P", "supriya.p595@nmims.in"],
], columns=["Name", "Email"])

team_df.index = range(1, len(team_df) + 1)   # number members from 1, not 0

with card():
    st.table(team_df)

    st.markdown(
        """
    **Programme:** MBA  
    **Institution:** SVKM’s Narsee Monjee Institute of Management Studies (NMIMS)  
    **Project:** Financial Analytics Capstone – **INVESTA** \n
    **Mentor:** Dr. Neha Chhabra Roy (Neha.ChhabraRoy@nmims.edu)
    """
    )
