import html

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from utils.constants import COMPANY_TICKERS
from utils.data_loader import get_fundamental_data
from utils.theme import card
from utils.selection import options_panel, selection_row, require_selection
from utils.plotting import show_chart, PURPLE, BLUE, DEEP_PURPLE, GRID, TITLE_SIZE
from models.fundamentals import compute_fundamentals, interpret

CARD_HEIGHT = 130   # header cards share one height
KPI_HEIGHT = 190    # KPI cards (with a small trend line) share one height

# ==================================================
# ================= FORMATTERS =====================
# ==================================================
def indian_group(n):
    """1234567 -> '12,34,567' (Indian digit grouping)."""
    s = f"{int(round(abs(n)))}"
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts) + "," + tail
    return ("-" if n < 0 else "") + s


def fmt_cr(x):
    return "N/A" if pd.isna(x) else f"₹{indian_group(x / 1e7)} Cr"


def fmt_mcap(x):
    if x is None or pd.isna(x):
        return "N/A"
    return f"₹{x / 1e12:.1f} L Cr" if x >= 1e12 else f"₹{indian_group(x / 1e7)} Cr"


def fmt_pct(x, dp=1):
    return "N/A" if pd.isna(x) else f"{x:.{dp}f}%"


def fmt_x(x, dp=1):
    return "N/A" if x is None or pd.isna(x) else f"{x:.{dp}f}x"


def fmt_num(x, dp=2):
    return "N/A" if x is None or pd.isna(x) else f"{x:.{dp}f}"


def fmt_inr(x, dp=2):
    return "N/A" if x is None or pd.isna(x) else f"₹{x:,.{dp}f}"


def na_or(m, key, formatter):
    """Format a metric, or say it does not apply (banks and NBFCs have no gross profit, EBITDA, etc.)."""
    if key in m.get("not_applicable", []):
        return "Not applicable (lender)"
    return formatter(m[key])


def yoy(x):
    return None if pd.isna(x) else f"{x:+.1f}% YoY"


def money_scale(*series):
    """Pick a readable rupee unit for a chart based on the largest value."""
    peak = max((s.abs().max() for s in series if len(s.dropna())), default=0)
    if peak >= 1e12:
        return 1e12, "₹ Lakh Cr"
    if peak >= 1e10:
        return 1e10, "₹ '000 Cr"
    return 1e7, "₹ Cr"


def kv_table(rows):
    df = pd.DataFrame(rows, columns=["Metric", "Value"])
    st.dataframe(df, hide_index=True, width="stretch")


def style_fig(fig, title, y_title=None, pct=False):
    fig.update_layout(
        title=dict(text=title, x=0.5, font=dict(size=TITLE_SIZE)),
        height=380,
        margin=dict(l=14, r=14, t=50, b=14),
        legend=dict(orientation="h", y=-0.15, x=0.5, xanchor="center"),
        hovermode="x unified",
        yaxis=dict(gridcolor=GRID, ticksuffix="%" if pct else ""),
    )
    if y_title:
        fig.update_yaxes(title=y_title)
    return fig


def bar_pair(a, b, name_a, name_b, title):
    scale, unit = money_scale(a, b)
    fig = go.Figure()
    fig.add_bar(x=a.index, y=a / scale, name=name_a, marker_color=PURPLE, opacity=0.85,
                customdata=a / 1e7, hovertemplate="%{y:.2f} (₹%{customdata:,.0f} Cr)")
    fig.add_bar(x=b.index, y=b / scale, name=name_b, marker_color=BLUE, opacity=0.85,
                customdata=b / 1e7, hovertemplate="%{y:.2f} (₹%{customdata:,.0f} Cr)")
    fig.update_layout(barmode="group")
    return style_fig(fig, title, unit)


def render_company(company, sector):
    ticker = COMPANY_TICKERS[company]

    data = get_fundamental_data(ticker)

    if data["income"].empty and not data["info"].get("marketCap"):
        st.error(f"Yahoo Finance returned no financial data for {ticker}. Try again later.")
        return

    m, t = compute_fundamentals(data)

    if not data["info_available"]:
        st.caption(
            "ℹ️ Yahoo's company summary was not available from this server just now, so the snapshot "
            f"figures and ratios ({len(m['derived'])} values) were calculated from Yahoo's latest annual "
            "statements and share price. Reload later to get Yahoo's own figures."
        )

    # ==================================================
    # ============ COMPANY AND CURRENT PRICE ===========
    # ==================================================
    c1, c2, c3 = st.columns([2, 1, 1])
    with card(c1, height=CARD_HEIGHT):
        # Name comes from Yahoo, so it is HTML-escaped before rendering
        initials = "".join(word[0] for word in company.split()[:2]).upper()
        st.markdown(
            f"""<div class="inv-co"><div class="inv-badge">{html.escape(initials)}</div><div>
            <div class="inv-co-name">{html.escape(m['name'] or company)}</div>
            <div class="inv-co-meta">{html.escape(ticker)} &nbsp;|&nbsp; {html.escape(sector)} &nbsp;|&nbsp; NSE</div>
            </div></div>""",
            unsafe_allow_html=True,
        )
    with card(c2, height=CARD_HEIGHT):
        st.metric(
            "Current Price",
            fmt_inr(m["price"]),
            None if pd.isna(m["price_change"]) else f"{m['price_change']:+.2f}%",
        )
    with card(c3, height=CARD_HEIGHT):
        st.metric("Market Cap", fmt_mcap(m["market_cap"]))

    # ==================================================
    # ========= REVENUE, NET PROFIT, ROE, EPS ==========
    # ==================================================
    # Yahoo's summary gives trailing-12-month values; the fallback uses the latest fiscal year
    latest_fy = t["revenue"].index[-1] if len(t["revenue"]) else "Latest FY"

    def period(key):
        return latest_fy if key in m["derived"] else "TTM"

    def spark(key):
        """Yearly values for the small trend line inside a KPI card (None hides it)."""
        series = t[key].dropna()
        return [round(float(v), 2) for v in series.values] if len(series) > 1 else None

    k1, k2, k3, k4 = st.columns(4)
    with card(k1, height=KPI_HEIGHT):
        st.metric(f"🗄 Revenue ({period('revenue')})", fmt_cr(m["revenue"]), yoy(m["revenue_growth"]),
                  chart_data=spark("revenue"), chart_type="area")
    with card(k2, height=KPI_HEIGHT):
        st.metric(f"📊 Net Profit ({period('net_income')})", fmt_cr(m["net_income"]), yoy(m["net_income_growth"]),
                  chart_data=spark("net_income"), chart_type="area")
    with card(k3, height=KPI_HEIGHT):
        st.metric("🎯 ROE", fmt_pct(m["roe"]), chart_data=spark("roe"), chart_type="area")
    with card(k4, height=KPI_HEIGHT):
        st.metric(f"🧾 EPS ({period('eps')})", fmt_inr(m["eps"], 1), chart_data=spark("eps"), chart_type="area")

    # ==================================================
    # ===== FINANCIAL PERFORMANCE / PROFITABILITY ======
    # ==================================================
    with card():
        st.markdown("#### 1. Financial Performance")
        st.caption("Revenue, earnings and growth trend")
        a, b = st.columns([1, 3])
        with a:
            kv_table([
                ["Revenue Growth", fmt_pct(m["revenue_growth"])],
                ["EBITDA Margin", na_or(m, "ebitda_margin", fmt_pct)],
                ["Net Profit Growth", fmt_pct(m["net_income_growth"])],
                ["EPS", fmt_inr(m["eps"], 1)],
            ])
        with b:
            show_chart(
                bar_pair(t["revenue"], t["net_income"], "Revenue", "Net Profit", "Revenue & Net Profit Trend"),
                key=f"rev_{company}", inset=False)

    with card():
        st.markdown("#### 2. Profitability & Returns")
        st.caption("How efficiently the company generates profits")
        a, b = st.columns([1, 3])
        with a:
            kv_table([
                ["Gross Margin", na_or(m, "gross_margin", fmt_pct)],
                ["Operating Margin", fmt_pct(m["operating_margin"])],
                ["Net Profit Margin", fmt_pct(m["net_margin"])],
                ["ROE", fmt_pct(m["roe"])],
                ["ROA", fmt_pct(m["roa"])],
                ["ROCE", fmt_pct(m["roce"])],
            ])
        with b:
            fig = go.Figure()
            for key, name, color in [("roce", "ROCE", DEEP_PURPLE), ("roe", "ROE", PURPLE), ("roa", "ROA", BLUE)]:
                s = t[key].dropna()
                if len(s):
                    fig.add_scatter(x=s.index, y=s.values, mode="lines+markers", name=name,
                                    line=dict(color=color, width=2), hovertemplate="%{y:.1f}%")
            show_chart(style_fig(fig, "Returns Trend", pct=True), key=f"ret_{company}", inset=False)

    # ==================================================
    # ======== FINANCIAL HEALTH / VALUATION ============
    # ==================================================
    with card():
        st.markdown("#### 3. Financial Health")
        st.caption("Liquidity, leverage and cash flows")
        a, b = st.columns([1, 3])
        with a:
            kv_table([
                ["Debt-to-Equity", fmt_num(m["debt_to_equity"])],
                ["Current Ratio", na_or(m, "current_ratio", fmt_num)],
                ["Quick Ratio", na_or(m, "quick_ratio", fmt_num)],
                ["Interest Coverage", fmt_x(m["interest_coverage"])],
            ])
        with b:
            show_chart(
                bar_pair(t["ocf"], t["fcf"], "Operating Cash Flow", "Free Cash Flow", "Operating vs Free Cash Flow"),
                key=f"cf_{company}", inset=False)

    with card():
        st.markdown("#### 4. Valuation Analysis")
        st.caption("Is the stock expensive or undervalued?")
        a, b = st.columns([1, 3])
        with a:
            kv_table([
                ["P/E Ratio", fmt_x(m["pe"])],
                ["P/B Ratio", fmt_x(m["pb"])],
                ["EV/EBITDA", na_or(m, "ev_ebitda", fmt_x)],
                ["Earnings Yield", fmt_pct(m["earnings_yield"])],
                ["Dividend Yield", fmt_pct(m["dividend_yield"])],
            ])
        with b:
            pe = t["pe"].dropna()
            fig = go.Figure()
            if len(pe):
                fig.add_scatter(x=pe.index, y=pe.values, mode="lines+markers", name="P/E",
                                line=dict(color=PURPLE, width=2), hovertemplate="%{y:.1f}x")
            fig = style_fig(fig, "P/E Ratio – Historical Trend")
            fig.update_yaxes(ticksuffix="x")
            show_chart(fig, key=f"pe_{company}", inset=False)

    # ==================================================
    # ================= INTERPRETATION =================
    # ==================================================
    with card():
        st.markdown("### 📌 Interpretation")
        bullets = interpret(m)
        if bullets:
            st.markdown("\n".join(f"- {b}" for b in bullets))
        else:
            st.info("Not enough reported data to generate an interpretation for this company.")



# ==================================================
# ================= PAGE SETUP =====================
# ==================================================
st.title("🏛 Fundamental Analysis")

# ==================================================
# ================= OPTIONS PANEL ==================
# ==================================================
with options_panel():
    sector, selected = selection_row()

require_selection(sector, selected, 1)


for tab, company in zip(st.tabs(selected), selected):
    with tab:
        render_company(company, sector)

st.caption(
    "Source: Yahoo Finance via yfinance. Snapshot figures and ratios are shown as Yahoo reports them; "
    "ROCE, interest coverage, earnings yield and the yearly trend charts are derived from Yahoo's "
    "annual statements."
)
