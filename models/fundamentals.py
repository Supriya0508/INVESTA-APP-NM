"""
Fundamental analysis on Yahoo Finance data.

Snapshot ratios are shown exactly as Yahoo reports them (`Ticker.info`).
Only metrics Yahoo does not publish (ROCE, interest coverage, earnings yield)
and the yearly trend charts are derived, from Yahoo's annual statements.
"""
import numpy as np
import pandas as pd


# --------------------------------------------------
# Helpers
# --------------------------------------------------
def fy_label(date):
    """Indian fiscal year label: 31-Mar-2025 -> FY25."""
    year = date.year if date.month <= 3 else date.year + 1
    return f"FY{year % 100:02d}"


def _num(x):
    """Yahoo value -> float, or NaN when Yahoo has no value."""
    try:
        return np.nan if x is None else float(x)
    except (TypeError, ValueError):
        return np.nan


def _pct(x):
    """Yahoo fraction (0.148) -> percent (14.8)."""
    return _num(x) * 100


def _row(df, *names):
    """First matching statement row as an ascending date-indexed Series."""
    if df is None or df.empty:
        return pd.Series(dtype=float)
    for name in names:
        if name in df.index:
            s = pd.to_numeric(df.loc[name], errors="coerce")
            s.index = pd.to_datetime(s.index)
            return s.sort_index()
    return pd.Series(dtype=float)


def _div(a, b):
    if isinstance(a, pd.Series) or isinstance(b, pd.Series):
        if isinstance(b, pd.Series):
            b = b.replace(0, np.nan)
        return a / b
    if pd.isna(a) or pd.isna(b) or b == 0:
        return np.nan
    return a / b


def _latest(s):
    s = s.dropna()
    return s.iloc[-1] if len(s) else np.nan


def _to_fy(s):
    s = s.dropna()
    s.index = [fy_label(d) for d in s.index]
    return s[~s.index.duplicated(keep="last")]


# --------------------------------------------------
# Main computation
# --------------------------------------------------
def compute_fundamentals(data):
    info = data["info"]
    inc, bal, cf = data["income"], data["balance"], data["cashflow"]
    history = data["history"]
    fast = data.get("fast", {})
    dividends = data.get("dividends", pd.Series(dtype=float))

    # ---------------- Annual statement rows (for trends) ----------------
    revenue = _row(inc, "Total Revenue", "Operating Revenue")
    net_income = _row(inc, "Net Income Common Stockholders", "Net Income")
    eps = _row(inc, "Diluted EPS", "Basic EPS")
    # Share count: Yahoo summary, else the quote feed, else the income statement
    shares = _num(info.get("sharesOutstanding"))
    if pd.isna(shares) or not shares:
        shares = _num(fast.get("shares"))
    if pd.isna(shares) or not shares:
        shares = _latest(_row(inc, "Diluted Average Shares", "Basic Average Shares"))
    if eps.dropna().empty and pd.notna(shares) and shares:
        eps = net_income / shares

    ebit = _row(inc, "EBIT")
    if ebit.dropna().empty:
        ebit = _row(inc, "Pretax Income").add(_row(inc, "Interest Expense"), fill_value=0)
    interest = _row(inc, "Interest Expense", "Interest Expense Non Operating")

    equity = _row(bal, "Stockholders Equity", "Common Stock Equity")
    assets = _row(bal, "Total Assets")
    cur_liab = _row(bal, "Current Liabilities")
    debt = _row(bal, "Total Debt")

    ocf = _row(cf, "Operating Cash Flow")
    fcf = _row(cf, "Free Cash Flow")

    years = revenue.dropna().index.union(net_income.dropna().index)

    def y(s):
        return s.reindex(years)

    roe = _div(y(net_income), y(equity)) * 100
    roa = _div(y(net_income), y(assets)) * 100
    # Capital employed = total assets − current liabilities; banks/NBFCs report no current
    # liabilities, so fall back to equity + total debt (the same capital from the funding side)
    capital_employed = (y(assets) - y(cur_liab)).fillna(y(equity) + y(debt))
    roce = _div(y(ebit), capital_employed) * 100

    pe_hist = pd.Series(np.nan, index=years)
    if not history.empty:
        for d in years:
            px = history[history.index <= d]
            if len(px) and pd.notna(y(eps).get(d)) and y(eps).get(d) != 0:
                pe_hist[d] = px.iloc[-1] / y(eps)[d]

    # ---------------- Snapshot: Yahoo values as reported ----------------
    price = _num(info.get("currentPrice") or info.get("regularMarketPrice"))
    prev = _num(info.get("previousClose") or info.get("regularMarketPreviousClose"))
    trailing_eps = _num(info.get("trailingEps"))
    de = _num(info.get("debtToEquity"))

    metrics = {
        "name": info.get("longName") or info.get("shortName"),
        "price": price,
        "price_change": _div(price - prev, prev) * 100,
        "market_cap": _num(info.get("marketCap")),

        "revenue": _num(info.get("totalRevenue")),
        "revenue_growth": _pct(info.get("revenueGrowth")),
        "net_income": _num(info.get("netIncomeToCommon")),
        "net_income_growth": _pct(info.get("earningsGrowth")),
        "eps": trailing_eps,
        "roe": _pct(info.get("returnOnEquity")),
        "roa": _pct(info.get("returnOnAssets")),
        "roce": _latest(roce),

        "gross_margin": _pct(info.get("grossMargins")),
        "operating_margin": _pct(info.get("operatingMargins")),
        "net_margin": _pct(info.get("profitMargins")),
        "ebitda_margin": _pct(info.get("ebitdaMargins")),

        # Yahoo reports debt-to-equity in percent (34.2 = 0.342x)
        "debt_to_equity": de / 100,
        "current_ratio": _num(info.get("currentRatio")),
        "quick_ratio": _num(info.get("quickRatio")),
        "interest_coverage": _div(_latest(y(ebit)), _latest(y(interest))),

        "pe": _num(info.get("trailingPE")),
        "pb": _num(info.get("priceToBook")),
        "ev_ebitda": _num(info.get("enterpriseToEbitda")),
        "earnings_yield": _div(trailing_eps, price) * 100,
        # yfinance already returns dividendYield in percent (1.48 = 1.48%)
        "dividend_yield": _num(info.get("dividendYield")),
    }

    # ---------------- Fallbacks when Yahoo's summary is unavailable ----------------
    # Yahoo sometimes rejects the summary request from cloud servers. Fill each missing
    # snapshot value from the latest annual statement, latest price and share count, and
    # record which values were calculated so the page can say so.
    derived = []

    def fill(key, value):
        if pd.isna(metrics[key]) and value is not None and pd.notna(value):
            metrics[key] = float(value)
            derived.append(key)

    if pd.isna(metrics["price"]):
        last = _num(fast.get("last_price"))
        metrics["price"] = last if pd.notna(last) else (float(history.iloc[-1]) if len(history) else np.nan)
    if pd.isna(metrics["price_change"]):
        prev_close = _num(fast.get("previous_close"))
        if pd.isna(prev_close) and len(history) > 1:
            prev_close = float(history.iloc[-2])
        metrics["price_change"] = _div(metrics["price"] - prev_close, prev_close) * 100
    price = metrics["price"]

    gross = _row(inc, "Gross Profit")
    op_inc = _row(inc, "Operating Income")
    ebitda = _row(inc, "EBITDA", "Normalized EBITDA")
    cur_assets = _row(bal, "Current Assets")
    inventory = _row(bal, "Inventory")
    cash = _row(bal, "Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments")
    rev_l, ni_l, eq_l = _latest(y(revenue)), _latest(y(net_income)), _latest(y(equity))
    eps_l = _latest(y(eps))
    mcap = _num(fast.get("market_cap"))
    if pd.isna(mcap) and pd.notna(price) and pd.notna(shares):
        mcap = price * shares

    def growth(series):
        s = series.dropna()
        return (s.iloc[-1] - s.iloc[-2]) / abs(s.iloc[-2]) * 100 if len(s) > 1 and s.iloc[-2] else np.nan

    fill("market_cap", mcap)
    fill("revenue", rev_l)
    fill("revenue_growth", growth(y(revenue)))
    fill("net_income", ni_l)
    fill("net_income_growth", growth(y(net_income)))
    fill("eps", eps_l)
    fill("roe", _latest(roe))
    fill("roa", _latest(roa))
    fill("gross_margin", _div(_latest(y(gross)), rev_l) * 100)
    op_l = _latest(y(op_inc))
    if pd.isna(op_l):
        # Banks and NBFCs report no Operating Income line; Yahoo's own operating margin for
        # them is close to pre-tax profit / revenue (HDFC Bank: 36.6% vs 37.6%), so use that
        op_l = _latest(y(_row(inc, "Pretax Income")))
    fill("operating_margin", _div(op_l, rev_l) * 100)
    fill("net_margin", _div(ni_l, rev_l) * 100)
    fill("ebitda_margin", _div(_latest(y(ebitda)), rev_l) * 100)
    fill("debt_to_equity", _div(_latest(y(debt)), eq_l))
    fill("current_ratio", _div(_latest(y(cur_assets)), _latest(y(cur_liab))))
    fill("quick_ratio", _div(_latest(y(cur_assets)) - (_latest(y(inventory)) if pd.notna(_latest(y(inventory))) else 0),
                             _latest(y(cur_liab))))
    if pd.notna(eps_l) and eps_l > 0:
        fill("pe", _div(price, eps_l))
    if pd.notna(eq_l) and eq_l > 0 and pd.notna(shares):
        fill("pb", _div(price, eq_l / shares))
    ebitda_l = _latest(y(ebitda))
    if pd.notna(ebitda_l) and ebitda_l > 0 and pd.notna(mcap):
        cash_l = _latest(y(cash))
        fill("ev_ebitda", _div(mcap + (_latest(y(debt)) if pd.notna(_latest(y(debt))) else 0)
                               - (cash_l if pd.notna(cash_l) else 0), ebitda_l))
    fill("earnings_yield", _div(metrics["eps"], price) * 100)
    if pd.notna(price) and len(dividends):
        recent = dividends[dividends.index >= pd.Timestamp.today() - pd.Timedelta(days=365)]
        fill("dividend_yield", recent.sum() / price * 100)
    metrics["derived"] = derived

    # Lenders (banks, NBFCs): their statements have interest income instead of cost of goods
    # sold, so gross margin, EBITDA margin, current / quick ratio and EV/EBITDA do not apply.
    # Yahoo reports 0.0 for some of these, which is a placeholder, not a real figure. Treat it
    # as not applicable so local and cloud runs show the same thing.
    is_lender = "Net Interest Income" in inc.index and "Gross Profit" not in inc.index
    not_applicable = []
    if is_lender:
        for key in ["gross_margin", "ebitda_margin", "current_ratio", "quick_ratio", "ev_ebitda"]:
            if pd.isna(metrics[key]) or metrics[key] == 0:
                metrics[key] = np.nan
                not_applicable.append(key)
    metrics["not_applicable"] = not_applicable

    trends = {
        "revenue": _to_fy(y(revenue)),
        "net_income": _to_fy(y(net_income)),
        "roe": _to_fy(roe),
        "roa": _to_fy(roa),
        "roce": _to_fy(roce),
        "ocf": _to_fy(y(ocf)),
        "fcf": _to_fy(y(fcf)),
        "pe": _to_fy(pe_hist),
        "eps": _to_fy(y(eps)),
    }

    return metrics, trends


# --------------------------------------------------
# Interpretation
# --------------------------------------------------
def interpret(m):
    """Four to five plain-language bullets driven by the metrics."""
    bullets = []

    g, ng = m["revenue_growth"], m["net_income_growth"]
    if pd.notna(g) or pd.notna(ng):
        parts = []
        if pd.notna(g):
            parts.append(f"revenue {g:+.1f}%")
        if pd.notna(ng):
            parts.append(f"earnings {ng:+.1f}%")
        trend = ("strong momentum" if all(pd.notna(v) and v > 10 for v in (g, ng))
                 else "positive growth" if all(pd.isna(v) or v > 0 for v in (g, ng))
                 else "mixed or declining growth")
        bullets.append(f"**Growth:** Year-on-year {' and '.join(parts)}, indicating {trend}.")

    roe = m["roe"]
    if pd.notna(roe):
        level = "strong" if roe >= 15 else "moderate" if roe >= 10 else "weak"
        bullets.append(f"**Profitability:** ROE of {roe:.1f}% indicates {level} returns on shareholders' capital"
                       + (f", with a net profit margin of {m['net_margin']:.1f}%." if pd.notna(m["net_margin"]) else "."))

    de, cr = m["debt_to_equity"], m["current_ratio"]
    if pd.notna(de) or pd.notna(cr):
        text = "**Financial health:** "
        if pd.notna(de):
            lev = "low" if de < 0.5 else "moderate" if de < 1.5 else "high"
            text += f"Debt-to-equity of {de:.2f} signals {lev} leverage"
        if pd.notna(cr):
            text += ("; a" if pd.notna(de) else "A") + f" current ratio of {cr:.2f} " \
                    + ("covers" if cr >= 1 else "does not fully cover") + " short-term obligations"
        bullets.append(text + ".")

    pe = m["pe"]
    if pd.notna(pe):
        view = "a premium valuation" if pe > 35 else "a reasonable valuation" if pe > 15 else "an inexpensive valuation"
        bullets.append(f"**Valuation:** At {pe:.1f}x earnings the stock trades at {view}"
                       + (f" and {m['pb']:.1f}x book value." if pd.notna(m["pb"]) else "."))
    elif pd.notna(m["eps"]) and m["eps"] < 0:
        bullets.append("**Valuation:** The company is loss-making, so Yahoo reports no P/E ratio.")

    dy = m["dividend_yield"]
    if pd.notna(dy):
        ey = m["earnings_yield"]
        bullets.append(f"**Shareholder returns:** Dividend yield is {dy:.2f}%"
                       + (f" and the earnings yield is {ey:.1f}%." if pd.notna(ey) else "."))

    return bullets[:5]
