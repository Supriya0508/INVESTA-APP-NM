import logging
import time

import yfinance as yf
import pandas as pd
import numpy as np
import streamlit as st

from utils.constants import COMPANY_TICKERS

logger = logging.getLogger(__name__)


def get_price_data(tickers, start, end):
    """
    Fetch adjusted close prices for given tickers.
    Columns are returned in the same order as `tickers` (yfinance sorts them
    alphabetically, which would otherwise mislabel columns downstream).
    """
    ticker_list = [tickers] if isinstance(tickers, str) else list(tickers)
    return yf_download_close(tuple(ticker_list), start, end).dropna()


def get_company_prices(companies, start, end):
    """
    Price data for a list of company names, with columns labelled by company.
    Companies with no data in the window are dropped and returned separately
    so the page can tell the user instead of silently returning nothing.
    """
    ticker_list = [COMPANY_TICKERS[c] for c in companies]

    raw = yf_download_close(tuple(ticker_list), start, end)

    missing = [c for c, t in zip(companies, ticker_list) if t not in raw.columns or raw[t].dropna().empty]
    available = [c for c in companies if c not in missing]

    if not available:
        return pd.DataFrame(), missing

    prices = raw[[COMPANY_TICKERS[c] for c in available]].dropna()
    prices.columns = available
    return prices, missing


@st.cache_data(show_spinner="Fetching price data from Yahoo Finance…", ttl=3600)
def yf_download_close(tickers, start, end):
    """Raw adjusted close prices (no row dropping), columns in `tickers` order."""
    ticker_list = list(tickers)
    data = yf.download(
        ticker_list,
        start=start,
        end=end,
        auto_adjust=True,
        progress=False
    )["Close"]

    if isinstance(data, pd.Series):
        data = data.to_frame(name=ticker_list[0])

    return data.reindex(columns=ticker_list)


def show_data_notes(prices, missing, start=None):
    """Tell the user about companies without data and a shortened common window."""
    if missing:
        st.warning("No price data for: " + ", ".join(missing) + ". They are excluded from this analysis.")
    if prices is not None and not prices.empty:
        first, last = prices.index.min().date(), prices.index.max().date()
        msg = f"Common data window: {first} → {last} ({len(prices)} trading days)."
        if start is not None and (pd.Timestamp(first) - pd.Timestamp(start)).days > 30:
            msg += (" The window starts later than the chosen start date because at least one "
                    "selected company has a shorter listing history.")
        st.caption(msg)


def get_returns(price_data, log_returns=False):
    """
    Compute returns from price data
    """
    if log_returns:
        returns = (price_data / price_data.shift(1)).apply(
            lambda x: pd.Series(np.log(x))
        )
    else:
        returns = price_data.pct_change()

    return returns.dropna()


INFO_KEYS = [
    "longName", "shortName", "currentPrice", "regularMarketPrice",
    "previousClose", "regularMarketPreviousClose", "marketCap",
    "trailingPE", "priceToBook", "enterpriseToEbitda", "trailingEps",
    "sharesOutstanding", "dividendYield", "totalRevenue", "netIncomeToCommon",
    "revenueGrowth", "earningsGrowth", "returnOnEquity", "returnOnAssets",
    "grossMargins", "operatingMargins", "profitMargins", "ebitdaMargins",
    "debtToEquity", "currentRatio", "quickRatio",
]
INFO_RETRIES = 3


class _NotAvailable(Exception):
    """Raised inside cached functions so an empty Yahoo response is not cached."""


@st.cache_data(show_spinner="Fetching company summary from Yahoo Finance…", ttl=6 * 3600)
def _cached_info(ticker):
    """
    Yahoo's summary endpoint (Ticker.info). On shared cloud servers Yahoo often rejects
    this request, so retry a few times and raise if it stays empty: st.cache_data does not
    cache exceptions, so a blocked request is retried on the next page load instead of
    being stored as "no data" for 6 hours.
    """
    tk = yf.Ticker(ticker)
    for attempt in range(INFO_RETRIES):
        try:
            info = tk.info or {}
            if info.get("marketCap") or info.get("currentPrice") or info.get("regularMarketPrice"):
                return {k: info.get(k) for k in INFO_KEYS}
        except Exception as exc:
            # OX Agent: [python-sensitive-data-protection] Error details logged server-side only; the page shows a generic note
            logger.warning("Yahoo summary request failed for %s (attempt %d): %s",
                           ticker, attempt + 1, type(exc).__name__)
        time.sleep(1.5 * (attempt + 1))
    raise _NotAvailable(ticker)


@st.cache_data(show_spinner="Fetching company financials from Yahoo Finance…", ttl=6 * 3600)
def _cached_statements(ticker):
    """Annual statements, price history, dividends and share count (Yahoo's other endpoints)."""
    tk = yf.Ticker(ticker)

    def _safe(getter):
        try:
            df = getter()
            return df if isinstance(df, pd.DataFrame) else pd.DataFrame()
        except Exception as exc:
            logger.warning("Yahoo statement request failed for %s: %s", ticker, type(exc).__name__)
            return pd.DataFrame()

    income = _safe(lambda: tk.income_stmt)
    balance = _safe(lambda: tk.balance_sheet)
    cashflow = _safe(lambda: tk.cashflow)
    if income.empty and balance.empty:
        raise _NotAvailable(ticker)

    try:
        history = tk.history(period="6y", auto_adjust=False)["Close"]
        history.index = history.index.tz_localize(None)
    except Exception:
        history = pd.Series(dtype=float)

    try:
        dividends = tk.dividends
        dividends.index = dividends.index.tz_localize(None)
    except Exception:
        dividends = pd.Series(dtype=float)

    fast = {}
    try:
        fi = tk.fast_info
        fast = {"last_price": fi.get("lastPrice"), "previous_close": fi.get("previousClose"),
                "market_cap": fi.get("marketCap"), "shares": fi.get("shares")}
    except Exception:
        pass

    return {"income": income, "balance": balance, "cashflow": cashflow,
            "history": history, "dividends": dividends, "fast": fast}


def get_fundamental_data(ticker):
    """
    Company snapshot + annual statements from yfinance.
    `info_available` tells the page whether Yahoo's summary values were returned; when
    they were not, the model fills the gaps from the annual statements.
    """
    try:
        info, info_available = _cached_info(ticker), True
    except _NotAvailable:
        info, info_available = {k: None for k in INFO_KEYS}, False

    try:
        data = _cached_statements(ticker)
    except _NotAvailable:
        data = {"income": pd.DataFrame(), "balance": pd.DataFrame(), "cashflow": pd.DataFrame(),
                "history": pd.Series(dtype=float), "dividends": pd.Series(dtype=float), "fast": {}}

    return {"info": info, "info_available": info_available, **data}
