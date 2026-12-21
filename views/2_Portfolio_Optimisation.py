import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from utils.data_loader import get_company_prices, get_returns, show_data_notes
from utils.plotting import (style, line_chart, show_chart, PALETTE, PURPLE, BLUE, DEEP_PURPLE, INK, CHART_TEXT,
                            PURPLE_FILL, BLUE_FILL, PURPLE_SCALE)
from utils.theme import card
from utils.selection import options_panel, selection_row, require_selection
from models.portfolio import (
    min_variance_portfolio,
    max_sharpe_portfolio,
    efficient_frontier,
)

TRADING_DAYS = 252
CARD_HEIGHT = 130          # metric cards share one height
PIE_TEXT_SIZE = 19         # donut labels ~6pt larger than the 12px default
PIE_LEGEND_SIZE = 17
PIE_CENTER_SIZE = 18


def annual_stats(weights, returns, rf):
    """Annualised return, volatility, Sharpe and variance for fixed weights."""
    w = weights.values
    mean, cov = returns.mean().values, returns.cov().values
    ret = float(w @ mean) * TRADING_DAYS
    var = float(w @ cov @ w) * TRADING_DAYS
    vol = np.sqrt(var)
    return {"return": ret, "vol": vol, "sharpe": (ret - rf) / vol if vol else np.nan, "variance": var}


def drawdown(weights, returns):
    value = (1 + returns @ weights).cumprod()
    return value / value.cummax() - 1


# ==================================================
# ================= PAGE SETUP =====================
# ==================================================
st.title("📈 Portfolio and Asset Allocation")
st.caption("Long-only portfolio optimisation")

# ==================================================
# ================= OPTIONS PANEL ==================
# ==================================================
with options_panel():
    sector, selected_banks = selection_row()

    c1, c2, c3, c4 = st.columns(4)

    start_date = c1.date_input(
        "Start Date",
        value=pd.to_datetime("2018-01-01")
    )
    end_date = c2.date_input("End Date")

    rf = c3.number_input(
        "Risk-Free Rate (Annual)",
        min_value=0.0,
        max_value=0.15,
        value=0.0625,
        step=0.005
    )

    investment = c4.number_input(
        "Investment Amount (₹)",
        min_value=100, max_value=10_000_000, value=100_000, step=100,
        help="Total amount to invest. Minimum ₹100, maximum ₹1 crore.",
    )

require_selection(sector, selected_banks, 2)

rf_daily = rf / TRADING_DAYS

# ==================================================
# ================= DATA ============================
# ==================================================
prices, missing = get_company_prices(selected_banks, start_date, end_date)
show_data_notes(prices, missing, start_date)

if prices is None or prices.empty or prices.shape[1] < 2:
    st.error("Not enough price data available for the selected inputs.")
    st.stop()

returns = get_returns(prices)

# ==================================================
# ================= OPTIMISATION ===================
# ==================================================
w_minvar = min_variance_portfolio(returns).clip(lower=0)
w_minvar = w_minvar / w_minvar.sum()
w_sharpe = max_sharpe_portfolio(returns, rf_daily).clip(lower=0)
w_sharpe = w_sharpe / w_sharpe.sum()

s_sharpe = annual_stats(w_sharpe, returns, rf)
s_minvar = annual_stats(w_minvar, returns, rf)

# ==================================================
# ================ DAILY RETURNS ===================
# ==================================================
with card():
    st.markdown("#### 📊 Daily Returns")
    show_chart(line_chart(returns * 100, y_title="Daily return (%)", y_suffix="%", hover_fmt=".2f"),
               key="pf_returns")

# ==================================================
# =============== PORTFOLIO METRICS ================
# ==================================================
st.subheader("Portfolio Metrics – Maximum Sharpe Portfolio")

k1, k2, k3, k4 = st.columns(4)
with card(k1, height=CARD_HEIGHT):
    st.metric("📈 Expected Annual Return", f"{s_sharpe['return'] * 100:.1f}%")
with card(k2, height=CARD_HEIGHT):
    st.metric("〰 Annual Volatility", f"{s_sharpe['vol'] * 100:.1f}%")
with card(k3, height=CARD_HEIGHT):
    st.metric("⚖ Sharpe Ratio", f"{s_sharpe['sharpe']:.2f}")
with card(k4, height=CARD_HEIGHT):
    st.metric("Σ Portfolio Variance", f"{s_sharpe['variance']:.4f}")

# ==================================================
# ============ OPTIMAL ALLOCATION ==================
# ==================================================
with card():
    st.markdown("#### Optimal Portfolio Allocation")
    col_donut, col_table = st.columns([3, 2])

    weights = w_sharpe.where(w_sharpe >= 0.0005, 0.0).sort_values(ascending=False)
    held = weights[weights > 0]
    not_held = list(weights[weights == 0].index)

    fig = go.Figure(go.Pie(
        labels=held.index, values=held.values, hole=0.5, sort=False,
        marker=dict(colors=PALETTE[:len(held)], line=dict(color="#0E0A24", width=2)),
        texttemplate="%{percent:.1%}", textposition="auto",
        insidetextfont=dict(size=PIE_TEXT_SIZE, color="#FFFFFF"),
        outsidetextfont=dict(size=PIE_TEXT_SIZE, color=CHART_TEXT),
        customdata=held.values * investment,
        hovertemplate="%{label}<br>%{percent:.1%}<br>₹%{customdata:,.0f}<extra></extra>",
    ))
    fig.update_layout(
        annotations=[dict(text="<b>Maximum<br>Sharpe<br>Portfolio</b>", showarrow=False,
                          font=dict(size=PIE_CENTER_SIZE, color=CHART_TEXT))],
        legend=dict(font=dict(size=PIE_LEGEND_SIZE), orientation="v", x=1.02, y=0.5,
                    yanchor="middle", xanchor="left"),
        uniformtext=dict(minsize=PIE_TEXT_SIZE - 2, mode="show"),
    )
    with col_donut:
        show_chart(style(fig, height=500, hovermode="closest").update_layout(
            legend=dict(orientation="v", x=1.02, y=0.5, yanchor="middle", xanchor="left")), key="pf_donut", inset=False)

    with col_table:
        st.markdown("<br>", unsafe_allow_html=True)
        st.dataframe(pd.DataFrame({
            "Company": weights.index,
            "Allocation (%)": [f"{v * 100:.1f}%" for v in weights.values],
            f"Amount of ₹{investment:,.0f}": [f"₹{v:,.0f}" for v in weights.values * investment],
            "Status": ["Allocated" if v > 0 else "0% – not allocated" for v in weights.values],
        }).style.map(lambda v: "color:#E05252;font-weight:600" if str(v).startswith("0%") else "",
                     subset=["Status"]),
            hide_index=True, width="stretch")
        if not_held:
            st.caption(f"0% allocation: {', '.join(not_held)}. The optimiser gave these companies no weight "
                       "because they did not improve the portfolio's risk-adjusted return.")

# ==================================================
# ============== EFFICIENT FRONTIER ================
# ==================================================
with card():
    st.markdown("#### Efficient Frontier")
    ef = efficient_frontier(returns)
    ef_ret, ef_risk = ef["Return"] * TRADING_DAYS * 100, ef["Risk"] * np.sqrt(TRADING_DAYS) * 100

    fig = go.Figure()
    fig.add_scatter(x=ef_risk, y=ef_ret, mode="lines+markers", name="Efficient Frontier",
                    line=dict(color=PURPLE, width=2), marker=dict(size=5), opacity=0.85,
                    hovertemplate="Risk: %{x:.2f}%<br>Return: %{y:.2f}%<extra></extra>")
    fig.add_scatter(x=[s_sharpe["vol"] * 100], y=[s_sharpe["return"] * 100], mode="markers+text",
                    name="Maximum Sharpe", marker=dict(size=14, color=DEEP_PURPLE),
                    text=[f"Max Sharpe ({s_sharpe['return'] * 100:.1f}%, {s_sharpe['vol'] * 100:.1f}%)"],
                    textposition="top left",
                    hovertemplate="Max Sharpe<br>Risk: %{x:.2f}%<br>Return: %{y:.2f}%<extra></extra>")
    fig.add_scatter(x=[s_minvar["vol"] * 100], y=[s_minvar["return"] * 100], mode="markers+text",
                    name="Minimum Variance", marker=dict(size=14, color=BLUE),
                    text=[f"Min Variance ({s_minvar['return'] * 100:.1f}%, {s_minvar['vol'] * 100:.1f}%)"],
                    textposition="bottom right",
                    hovertemplate="Min Variance<br>Risk: %{x:.2f}%<br>Return: %{y:.2f}%<extra></extra>")
    show_chart(style(fig, None, "Expected Return", "Portfolio Risk (Volatility)", height=560,
                     hovermode="closest", y_suffix="%").update_xaxes(ticksuffix="%"), key="pf_frontier")

# ==================================================
# ============== CORRELATION MATRIX ================
# ==================================================
with card():
    st.markdown("#### Correlation Matrix")
    corr = returns.corr()
    # Fixed 0→1 scale so shades always mean the same thing: darker = lower, brighter = higher correlation
    text_colours = [[INK if v >= 0.85 else "#FFFFFF" for v in row] for row in corr.values]
    fig = go.Figure(go.Heatmap(
        z=corr.values, x=corr.columns, y=corr.index, colorscale=PURPLE_SCALE, zmin=0, zmax=1,
        colorbar=dict(title="Correlation", tickvals=[0, 0.25, 0.5, 0.75, 1]),
        xgap=2, ygap=2,
        hovertemplate="%{y} × %{x}<br>Correlation: %{z:.2f}<extra></extra>",
    ))
    for i, row_name in enumerate(corr.index):
        for j, col_name in enumerate(corr.columns):
            fig.add_annotation(x=col_name, y=row_name, text=f"{corr.iat[i, j]:.2f}", showarrow=False,
                               font=dict(size=15, color=text_colours[i][j]))
    fig.update_yaxes(autorange="reversed")
    show_chart(style(fig, height=max(440, 95 * len(corr)), hovermode="closest", legend=False), key="pf_corr")

# ==================================================
# ============== PORTFOLIO DRAWDOWN ================
# ==================================================
with card():
    st.markdown("#### Portfolio Drawdown")
    dd_sharpe = drawdown(w_sharpe, returns) * 100
    dd_minvar = drawdown(w_minvar, returns) * 100
    fig = go.Figure()
    fig.add_scatter(x=dd_sharpe.index, y=dd_sharpe, name="Max Sharpe", fill="tozeroy",
                    line=dict(color=PURPLE, width=1.2), fillcolor=PURPLE_FILL,
                    hovertemplate="%{y:.2f}%")
    fig.add_scatter(x=dd_minvar.index, y=dd_minvar, name="Min Variance", fill="tozeroy",
                    line=dict(color=BLUE, width=1.2), fillcolor=BLUE_FILL,
                    hovertemplate="%{y:.2f}%")
    show_chart(style(fig, None, "Drawdown", height=460, y_suffix="%"), key="pf_drawdown")

# ==================================================
# ================= INTERPRETATION =================
# ==================================================
top = w_sharpe.idxmax()
avg_corr = corr.values[np.triu_indices_from(corr.values, k=1)].mean()
st.markdown(f"""
### 📌 Interpretation
- Portfolios are constructed under **full-investment** and **long-only** constraints.
- The **maximum Sharpe portfolio** targets the best risk-adjusted return: an expected **{s_sharpe['return'] * 100:.1f}%**
  a year at **{s_sharpe['vol'] * 100:.1f}%** volatility (Sharpe {s_sharpe['sharpe']:.2f}). Its largest holding is
  **{top}** at {w_sharpe[top] * 100:.0f}% (₹{w_sharpe[top] * investment:,.0f} of ₹{investment:,.0f}).
- The **minimum variance portfolio** prioritises risk reduction: {s_minvar['vol'] * 100:.1f}% volatility for an
  expected {s_minvar['return'] * 100:.1f}% return.
- The average pairwise correlation is **{avg_corr:.2f}**; {'high correlation limits diversification benefits' if avg_corr > 0.6 else 'moderate-to-low correlation helps diversification'}.
- The worst drawdown was **{dd_sharpe.min():.1f}%** for Max Sharpe and **{dd_minvar.min():.1f}%** for Min Variance.
""")
