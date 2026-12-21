import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from utils.constants import COMPANY_TICKERS, SECTOR_COMPANIES
from utils.data_loader import yf_download_close
from utils.plotting import style, show_chart, PALETTE, BLUE, GREEN, RED, PURPLE, GREY, PURPLE_FILL, CHART_TEXT
from utils.selection import options_panel, selection_row, require_selection
from models.algo_trading import run_algo_strategy
from models.technical import ALGO_STRATEGIES, STAT_ARB_STRATEGY, Z_ENTRY, pick_pair

MIN_ROWS = 260      # 200-day SMA plus some history to trade on


@st.cache_data(show_spinner="Backtesting strategies…")
def run_strategies(price_series, strategy, rf, pair_series=None, pair_name=None):
    return run_algo_strategy(strategy, price_series, rf, pair_series, pair_name)


# ==================================================
# ================= PAGE SETUP =====================
# ==================================================
st.title("🤖 Algo Trading")
st.caption("Backtest rule-based strategies against Buy & Hold. Workflow: Volatility → Trading Signals")

# ==================================================
# ================= OPTIONS PANEL ==================
# ==================================================
with options_panel():
    sector, selected = selection_row()

    c1, c2, c3, c4, c5 = st.columns(5)

    start_date = c1.date_input(
        "Start Date",
        value=pd.to_datetime("2021-01-01")
    )
    end_date = c2.date_input("End Date")

    rf = c3.number_input(
        "Risk-Free Rate (Annual)",
        min_value=0.0,
        max_value=0.15,
        value=0.065,
        step=0.005
    )

    strategy_group = c4.selectbox("Strategy", ALGO_STRATEGIES)

    investment = c5.number_input(
        "Investment Amount (₹)",
        min_value=100, max_value=10_000_000, value=100_000, step=100,
        help="Minimum ₹100, maximum ₹1 crore.",
    )

require_selection(sector, selected, 1)

# ==================================================
# ================= DATA ===========================
# ==================================================
# Pairs trading needs a sector peer, so the whole sector is downloaded for that strategy
if strategy_group == STAT_ARB_STRATEGY:
    universe = {name: COMPANY_TICKERS[name] for name in SECTOR_COMPANIES[sector]}
    st.info(
        "**Statistical Arbitrage (pairs trading)** trades each company against its most correlated peer in "
        f"{sector}. When the price gap moves more than {Z_ENTRY:.0f} standard deviations from normal, the "
        "strategy buys the cheap side and sells the expensive side, and exits when the gap returns to normal."
    )
else:
    universe = {name: COMPANY_TICKERS[name] for name in selected}
ticker_names = {t: n for n, t in universe.items()}
prices_all = yf_download_close(tuple(universe.values()), start_date, end_date)

for tab, bank in zip(st.tabs(selected), selected):
    with tab:
        ticker = COMPANY_TICKERS[bank]
        price_series = prices_all[ticker].dropna().astype(float)

        if len(price_series) < MIN_ROWS:
            st.error("Not enough price data for these strategies: choose an earlier start date "
                     "(at least about 13 months of prices are needed).")
            continue

        # ==================================================
        # ================= PRICE PLOT =====================
        # ==================================================
        st.subheader(f"📈 Price Series – {bank}")

        fig = go.Figure()
        fig.add_scatter(x=price_series.index, y=price_series.rolling(20).min(), name="20-day low",
                        line=dict(color=PURPLE, width=0), hovertemplate="₹%{y:,.2f}", showlegend=False)
        fig.add_scatter(x=price_series.index, y=price_series, name="Price", fill="tonexty",
                        fillcolor=PURPLE_FILL, line=dict(color=PURPLE, width=2),
                        hovertemplate="₹%{y:,.2f}")
        show_chart(style(fig, f"{bank} Price Movement", "Price (₹)", y_prefix="₹", legend=False),
                   key=f"price_{bank}")

        # ==================================================
        # =============== STRATEGY EXECUTION ===============
        # ==================================================
        if strategy_group == STAT_ARB_STRATEGY:
            peers = [t for t in universe.values() if t != ticker]
            pair_ticker, pair_corr = pick_pair(prices_all, ticker, peers)
            if pair_ticker is None:
                st.warning("No sector peer with enough price history to form a pair.")
                continue
            st.caption(f"Pair: **{ticker_names[pair_ticker]}** (correlation of daily returns {pair_corr:.2f}).")
            results = run_strategies(price_series, strategy_group, rf,
                                     prices_all[pair_ticker].dropna(), ticker_names[pair_ticker])
        else:
            results = run_strategies(price_series, strategy_group, rf)

        # ---------------- Buy & Hold Benchmark (same window as the strategies) ----------------
        returns = results[0]["Data"]["Returns"]
        bh_ann_return = ((returns.mean() + 1) ** 252 - 1) * 100
        bh_std = returns.std() * (252 ** 0.5) * 100

        # ==================================================
        # =============== SUMMARY TABLE ====================
        # ==================================================
        st.subheader("📊 Strategy Performance Summary")

        def final_value(r):
            return investment * (1 + r["Data"]["AlgoRet"]).prod()

        bh_value = investment * (1 + returns).prod()

        summary_df = pd.DataFrame([
            {
                "Strategy": r["Strategy"],
                "Annualized Return (%)": round(r["AnnualizedReturn"], 2),
                "Volatility (Std Dev %)": round(r["StdDev"], 2),
                "Sharpe Ratio": round(r["SharpeRatio"], 3),
                "Number of Trades": int(r["Trades"]),
                f"Value of ₹{investment:,.0f}": f"₹{final_value(r):,.0f}",
            }
            for r in results
        ] + [{
            "Strategy": "Buy & Hold (benchmark)",
            "Annualized Return (%)": round(bh_ann_return, 2),
            "Volatility (Std Dev %)": round(bh_std, 2),
            "Sharpe Ratio": round((bh_ann_return / 100 - rf) / (bh_std / 100), 3),
            "Number of Trades": 1,
            f"Value of ₹{investment:,.0f}": f"₹{bh_value:,.0f}",
        }])

        st.dataframe(summary_df, width="stretch", hide_index=True)

        # ==================================================
        # =============== COMPARISON PLOTS =================
        # ==================================================
        if len(results) > 1:
            st.subheader("📈 Strategy Comparison")
            strat = summary_df.iloc[:-1]

            col1, col2 = st.columns(2)
            with col1:
                fig = go.Figure(go.Bar(x=strat["Annualized Return (%)"], y=strat["Strategy"], orientation="h",
                                       marker_color=PURPLE, opacity=0.85, hovertemplate="%{y}<br>%{x:.2f}%<extra></extra>"))
                show_chart(style(fig, "Annualized Return (%)", hovermode="closest", height=320, legend=False),
                           inset=False, key=f"ret_{bank}")
            with col2:
                fig = go.Figure(go.Bar(x=strat["Sharpe Ratio"], y=strat["Strategy"], orientation="h",
                                       marker_color=BLUE, opacity=0.85, hovertemplate="%{y}<br>%{x:.3f}<extra></extra>"))
                fig.add_vline(x=0, line_dash="dash", line_color=GREY)
                show_chart(style(fig, "Sharpe Ratio", hovermode="closest", height=320, legend=False),
                           inset=False, key=f"sharpe_{bank}")

            # ==================================================
            # =============== RISK–RETURN ======================
            # ==================================================
            st.subheader("⚖ Risk–Return Comparison")

            fig = go.Figure()
            fig.add_scatter(
                x=[r["StdDev"] for r in results], y=[r["AnnualizedReturn"] for r in results],
                mode="markers+text", text=[r["Strategy"] for r in results], textposition="top center",
                marker=dict(size=14, color=PURPLE), name="Strategies",
                hovertemplate="%{text}<br>Risk: %{x:.2f}%<br>Return: %{y:.2f}%<extra></extra>",
            )
            fig.add_scatter(
                x=[bh_std], y=[bh_ann_return], mode="markers", marker=dict(size=16, symbol="x", color=BLUE),
                name="Buy & Hold", hovertemplate="Buy & Hold<br>Risk: %{x:.2f}%<br>Return: %{y:.2f}%<extra></extra>",
            )
            show_chart(style(fig, None, "Annualized Return (%)", "Risk (Std Dev %)",
                             hovermode="closest", height=420), key=f"rr_{bank}")

        # ==================================================
        # ============ STRATEGY DETAILS ====================
        # ==================================================
        st.subheader("🔍 Strategy Details")
        st.info(
            "⬇ Expand the sections below to explore **strategy-level signals, indicators, "
            "and cumulative performance vs Buy & Hold**."
        )

        for r in results:
            with st.expander(f"📌 {r['Strategy']}"):
                df = r["Data"].copy()

                # ---------- PRICE + INDICATORS + BUY/SELL ----------
                fig = go.Figure()
                fig.add_scatter(x=df.index, y=df["Price"], name="Price", line=dict(color=CHART_TEXT, width=1.2), opacity=0.7,
                                hovertemplate="₹%{y:,.2f}")
                for i, col in enumerate(r["Overlays"]):
                    fig.add_scatter(x=df.index, y=df[col], name=col, line=dict(dash="dash", width=1.3,
                                    color=PALETTE[(i + 1) % len(PALETTE)]), hovertemplate="₹%{y:,.2f}")

                if "Signal" in df.columns:
                    buys = df[df["Signal"] == 1]
                    sells = df[df["Signal"] == -1]
                    fig.add_scatter(x=buys.index, y=buys["Price"], mode="markers", name="Buy / cover",
                                    marker=dict(symbol="triangle-up", size=10, color=GREEN),
                                    hovertemplate="Buy ₹%{y:,.2f}")
                    fig.add_scatter(x=sells.index, y=sells["Price"], mode="markers", name="Sell / short",
                                    marker=dict(symbol="triangle-down", size=10, color=RED),
                                    hovertemplate="Sell ₹%{y:,.2f}")

                show_chart(style(fig, "Price, Indicators & Trade Signals", "Price (₹)",
                                      y_prefix="₹", height=460), key=f"sig_{bank}_{r['Strategy']}")

                # ---------- INDICATOR ----------
                ind = r["Indicator"]
                if ind:
                    fig = go.Figure()
                    fig.add_scatter(x=df.index, y=df[ind["column"]], name=ind["column"],
                                    line=dict(color=PURPLE, width=1.6), fill="tozeroy", fillcolor=PURPLE_FILL,
                                    hovertemplate="%{y:.2f}")
                    for level, label in ind["levels"]:
                        colour = GREY if level == 0 else (RED if level > 0 else GREEN)
                        fig.add_hline(y=level, line_dash="dash", line_color=colour, annotation_text=label)
                    show_chart(style(fig, ind["column"], ind["column"], height=340, legend=False),
                               key=f"ind_{bank}_{r['Strategy']}")

                # ---------- PERFORMANCE ----------
                strategy_line = (1 + df["AlgoRet"]).cumprod() - 1
                bh_line = (1 + df["Returns"]).cumprod() - 1

                fig = go.Figure()
                fig.add_scatter(x=df.index, y=strategy_line * 100, name="Strategy",
                                line=dict(color=PURPLE), hovertemplate="%{y:.2f}%")
                fig.add_scatter(x=df.index, y=bh_line * 100, name="Buy & Hold",
                                line=dict(color=BLUE), hovertemplate="%{y:.2f}%")
                show_chart(style(fig, "Cumulative Returns", "Cumulative return (%)",
                                 y_suffix="%", height=420), key=f"cum_{bank}_{r['Strategy']}")

# ==================================================
# =============== INTERPRETATION ===================
# ==================================================
st.markdown("""
### 📌 Interpretation

**Strategies**
- **Moving Average Crossover (50/200 SMA):** follows the long-term trend; long when the 50-day average is above the 200-day.
- **Mean Reversion (20-day z-score):** buys when the price is more than 2σ below its 20-day average and sells when it is 2σ above, exiting at the average.
- **Momentum (63-day rate of change):** long after a 3-month gain above 5%, short after a fall of more than 5%.
- **Statistical Arbitrage (pairs trading):** trades the price gap with the most correlated sector peer when it is unusually wide.
- Each strategy is shown Long-Only, Short-Only and Long-Short. Positions earn the next day's return, so there is no look-ahead.

**Strategy Line**
- Represents cumulative returns from rule-based trading.
- Capital is deployed only when signals are active.
- Captures timing and execution efficiency.

**Buy & Hold Line**
- Represents passive investment over the same period.
- Serves as the benchmark for performance comparison.

**Key Insight**
- Strategy outperforming Buy & Hold indicates alpha.
- Smoother curves imply risk reduction even with similar returns.
""")
