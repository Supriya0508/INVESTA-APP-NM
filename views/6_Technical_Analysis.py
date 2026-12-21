import html
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from utils.constants import COMPANY_TICKERS
from utils.data_loader import yf_download_close
from utils.plotting import style, show_chart, PURPLE, BLUE, DEEP_PURPLE, GREEN, RED, GREY
from utils.theme import card
from utils.selection import options_panel, selection_row, require_selection
from models.technical import TA_STRATEGIES, RSI_LOW, RSI_HIGH, analyse, BULLISH, BEARISH

PERIODS = {"6 Months": 182, "1 Year": 365, "2 Years": 730, "3 Years": 1095, "5 Years": 1825}
WARMUP_DAYS = 120   # extra history so the 50-day EMA and MACD are settled from the first displayed day
SIGNAL_STYLE = {
    BULLISH: (GREEN, "rgba(67,160,71,0.14)", "📈", "Positive trend indicated by the selected strategy"),
    BEARISH: (RED, "rgba(224,82,82,0.14)", "📉", "Negative trend indicated by the selected strategy"),
    "NEUTRAL": (GREY, "rgba(158,158,158,0.14)", "➖", "No sufficiently clear direction from the selected strategy"),
}
MARKER_STYLE = {   # name -> (symbol, colour)
    "Golden Cross": ("circle", GREEN), "Death Cross": ("x", RED),
    "Bullish crossover": ("triangle-up", GREEN), "Bearish crossover": ("triangle-down", RED),
}


def add_markers(fig, df, dates, column, name, row=None):
    dates = [d for d in dates if d in df.index]
    if not dates:
        return
    symbol, color = MARKER_STYLE[name]
    kwargs = dict(row=row, col=1) if row else {}
    fig.add_scatter(x=dates, y=df.loc[dates, column], mode="markers", name=name,
                    marker=dict(symbol=symbol, size=12, color=color, line=dict(width=1, color="white")),
                    hovertemplate=f"{name}<br>%{{x|%d %b %Y}}<br>%{{y:,.2f}}<extra></extra>", **kwargs)


def price_trace(df, name="Stock price"):
    return go.Scatter(x=df.index, y=df["Price"], name=name, mode="lines",
                      line=dict(color=BLUE, width=2), opacity=0.9, hovertemplate="₹%{y:,.2f}")


def two_panel():
    return make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.06, row_heights=[0.55, 0.45])


def chart(out, strategy, company, view):
    df = out["data"].loc[view:]
    title = f"{company} – {strategy}"
    kind = out["kind"]

    if kind == "crossover":
        fast, slow = out["labels"]["Fast"], out["labels"]["Slow"]
        fig = go.Figure(price_trace(df))
        fig.add_scatter(x=df.index, y=df["Fast"], name=fast, line=dict(color=PURPLE, width=2),
                        hovertemplate="₹%{y:,.2f}")
        fig.add_scatter(x=df.index, y=df["Slow"], name=slow, line=dict(color=DEEP_PURPLE, width=2, dash="dash"),
                        hovertemplate="₹%{y:,.2f}")
        for name, dates in out["markers"].items():
            add_markers(fig, df, dates, "Fast", name)
        return style(fig, title, "Price (₹)", y_prefix="₹", height=480)

    fig = two_panel()

    fig.add_trace(price_trace(df), row=1, col=1)

    if kind == "rsi":
        fig.add_scatter(x=df.index, y=df["RSI"], name="RSI (14)", line=dict(color=PURPLE, width=2),
                        hovertemplate="%{y:.1f}", row=2, col=1)
        fig.add_hline(y=RSI_HIGH, line_dash="dash", line_color=RED, annotation_text=f"{RSI_HIGH} Overbought", row=2, col=1)
        fig.add_hline(y=RSI_LOW, line_dash="dash", line_color=GREEN, annotation_text=f"{RSI_LOW} Oversold", row=2, col=1)
        fig.update_yaxes(range=[0, 100], title="RSI", row=2, col=1)
    elif kind == "macd":
        colors = [GREEN if v >= 0 else RED for v in df["Histogram"]]
        fig.add_bar(x=df.index, y=df["Histogram"], name="Histogram", marker_color=colors, opacity=0.45,
                    hovertemplate="%{y:.2f}", row=2, col=1)
        fig.add_scatter(x=df.index, y=df["MACD"], name="MACD Line", line=dict(color=BLUE, width=2),
                        hovertemplate="%{y:.2f}", row=2, col=1)
        fig.add_scatter(x=df.index, y=df["Signal"], name="Signal Line", line=dict(color=PURPLE, width=2),
                        hovertemplate="%{y:.2f}", row=2, col=1)
        add_markers(fig, df, out["markers"]["Bullish crossover"], "MACD", "Bullish crossover", row=2)
        add_markers(fig, df, out["markers"]["Bearish crossover"], "MACD", "Bearish crossover", row=2)
        fig.update_yaxes(title="MACD", row=2, col=1)
    fig.update_yaxes(title="Price (₹)", tickprefix="₹", row=1, col=1)
    return style(fig, title, height=620)

def result_box(signal, company, ticker, strategy, values, as_of, why):
    color, bg, icon, tagline = SIGNAL_STYLE[signal]
    now = datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%d %b %Y, %I:%M %p IST")
    vals = "".join(
        f"<div style='flex:1;min-width:150px'><div style='opacity:.7;font-size:.85rem'>{html.escape(k)}</div>"
        f"<div style='font-weight:600'>{html.escape(str(v))}</div></div>"
        for k, v in values.items()
    )
    # Values are HTML-escaped because this block renders with unsafe_allow_html
    st.markdown(f"""
<div style="border:1px solid {color};border-radius:12px;padding:18px;margin:8px 0">
  <div style="display:flex;justify-content:space-between;align-items:center">
    <b>INVESTA – Analysis Result</b>
    <span style="background:{bg};color:{color};padding:2px 10px;border-radius:10px;font-size:.85rem">Analysis complete</span>
  </div>
  <div style="background:{bg};border-radius:10px;text-align:center;padding:16px;margin:12px 0">
    <div style="font-size:1.8rem">{icon}</div>
    <div style="color:{color};font-size:2rem;font-weight:700">{signal}</div>
    <div style="opacity:.8">{tagline}</div>
  </div>
  <div style="display:flex;flex-wrap:wrap;gap:12px;margin-bottom:10px">
    <div style="flex:1;min-width:150px"><div style="opacity:.7;font-size:.85rem">Company</div><div style="font-weight:600">{html.escape(company)}</div></div>
    <div style="flex:1;min-width:150px"><div style="opacity:.7;font-size:.85rem">NSE Ticker</div><div style="font-weight:600">{html.escape(ticker)}</div></div>
    <div style="flex:1;min-width:150px"><div style="opacity:.7;font-size:.85rem">Strategy</div><div style="font-weight:600">{html.escape(strategy)}</div></div>
  </div>
  <div style="display:flex;flex-wrap:wrap;gap:12px;margin-bottom:10px">{vals}</div>
  <div style="opacity:.7;font-size:.85rem">Data as of {as_of:%d %b %Y} · Analysis run {now}</div>
  <hr style="opacity:.2">
  <b>Why is this stock showing a {signal.title()} signal?</b>
  <div style="background:{bg};border-left:4px solid {color};padding:10px 14px;margin-top:8px;border-radius:6px">{html.escape(why)}</div>
</div>
""", unsafe_allow_html=True)




# ==================================================
# ================= PAGE SETUP =====================
# ==================================================
st.title("📐 Technical Analysis")
st.caption("Is the stock showing a Bullish or Bearish trend? Pick a strategy and read the signal.")

# ==================================================
# ================= OPTIONS PANEL ==================
# ==================================================
with options_panel():
    sector, selected = selection_row()

    c1, c2 = st.columns(2)
    strategy = c1.selectbox("Select Trading Strategy", TA_STRATEGIES)
    period = c2.selectbox("Chart Period", list(PERIODS), index=1)

require_selection(sector, selected, 1)

# ==================================================
# ================= DATA ===========================
# ==================================================
end = datetime.today().date() + timedelta(days=1)
view_start = pd.Timestamp(end - timedelta(days=PERIODS[period]))
tickers = tuple(COMPANY_TICKERS[c] for c in selected)
prices_all = yf_download_close(tickers, end - timedelta(days=PERIODS[period] + WARMUP_DAYS), end)

# ==================================================
# ============ PER-COMPANY ANALYSIS ================
# ==================================================
for tab, company in zip(st.tabs(selected), selected):
    with tab:
        ticker = COMPANY_TICKERS[company]
        prices = prices_all[ticker].dropna()
        if len(prices) < 80:
            st.warning(f"Not enough price history for {company} to compute the indicators.")
            continue

        price, prev = prices.iloc[-1], prices.iloc[-2]

        # ---------------- Company ----------------
        with st.container(border=True, key=f"tech_head_{ticker}"):
            c1, c2 = st.columns([3, 2])
            c1.markdown(f"### {company}")
            c1.markdown(f"**NSE Ticker: {ticker.removesuffix('.NS')}**")
            c2.metric("Current Price", f"₹{price:,.2f}", f"{(price / prev - 1) * 100:+.2f}%")

        # ---------------- Chart + analysis ----------------
        out = analyse(prices, strategy)

        show_chart(chart(out, strategy, company, view_start), key=f"tech_{ticker}")

        cols = st.columns(len(out["values"]))
        for col, (k, v) in zip(cols, out["values"].items()):
            with card(col, height=120):
                st.metric(k, v)

        # ---------------- Final signal ----------------
        result_box(out["signal"], company, ticker.removesuffix(".NS"), strategy, out["values"],
                   prices.index[-1], out["why"])

st.caption(
    "Simplified, rule-based interpretations for learning purposes. Signals use the latest available "
    "indicator values from Yahoo Finance daily prices and are not investment advice."
)
