"""
Technical indicators and Bullish / Bearish / Neutral signals.

Signals are computed from the latest indicator values. RSI, Mean Reversion
and Statistical Arbitrage signals also require a reversal (the indicator
turning back), so a stock that is merely stretched is reported as Neutral
until it turns.
"""
import numpy as np
import pandas as pd
from statsmodels.tsa.stattools import coint

BULLISH, BEARISH, NEUTRAL = "BULLISH", "BEARISH", "NEUTRAL"

SMA_SHORT_STRATEGY = "SMA Crossover (7, 14)"
SMA_STRATEGY = "Moving Average Crossover (50/200 SMA)"
EMA_STRATEGY = "Exponential Moving Average (20/50 EMA)"
RSI_STRATEGY = "Relative Strength Index (RSI 14)"
MACD_STRATEGY = "MACD (12, 26, 9)"
MEAN_REV_STRATEGY = "Mean Reversion (20-day z-score)"
MOMENTUM_STRATEGY = "Momentum (63-day rate of change)"
STAT_ARB_STRATEGY = "Statistical Arbitrage (pairs trading)"

# Technical Analysis page: latest Bullish / Bearish / Neutral signal
TA_STRATEGIES = [SMA_SHORT_STRATEGY, EMA_STRATEGY, RSI_STRATEGY, MACD_STRATEGY]
# Algo Trading page: backtested against Buy & Hold (models/algo_trading.py)
ALGO_STRATEGIES = [SMA_STRATEGY, MEAN_REV_STRATEGY, MOMENTUM_STRATEGY, STAT_ARB_STRATEGY]
STRATEGIES = TA_STRATEGIES + [s for s in ALGO_STRATEGIES if s not in TA_STRATEGIES]

SMA_SHORT_FAST, SMA_SHORT_SLOW = 7, 14
MA_FAST, MA_SLOW = 50, 200
EMA_FAST, EMA_SLOW = 20, 50
MA_NEUTRAL_BAND = 0.005          # fast/slow average within 0.5% of each other -> no clear trend
RSI_PERIOD, RSI_LOW, RSI_HIGH = 14, 30, 70
MACD_FAST, MACD_SLOW, MACD_SIGNAL = 12, 26, 9
MR_WINDOW, Z_ENTRY = 20, 2.0     # mean reversion window and |z| entry level
MOM_WINDOW, MOM_THRESHOLD = 63, 5.0   # ~3 months; |ROC| above 5% counts as a trend
PAIR_LOOKBACK, PAIR_Z_WINDOW = 252, 60
COINT_PVALUE = 0.10
LOOKBACK = 5                     # sessions to look back for a recent extreme
RECENT_CROSS = 10                # sessions within which a MACD crossover counts as recent


# --------------------------------------------------
# Indicators
# --------------------------------------------------
def sma(series, window):
    return series.rolling(window).mean()


def ema(series, span):
    return series.ewm(span=span, adjust=False, min_periods=span).mean()


def rsi(series, period=RSI_PERIOD):
    """Wilder's RSI."""
    delta = series.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    return (100 - 100 / (1 + rs)).fillna(100)


def macd(series, fast=MACD_FAST, slow=MACD_SLOW, signal=MACD_SIGNAL):
    line = series.ewm(span=fast, adjust=False).mean() - series.ewm(span=slow, adjust=False).mean()
    sig = line.ewm(span=signal, adjust=False).mean()
    return pd.DataFrame({"MACD": line, "Signal": sig, "Histogram": line - sig})


def zscore(series, window):
    return (series - series.rolling(window).mean()) / series.rolling(window).std()


def crossovers(diff):
    """Dates where `diff` changes sign. Returns (up_dates, down_dates)."""
    sign = np.sign(diff.dropna())
    change = sign.diff()
    return list(change[change > 0].index), list(change[change < 0].index)


def pick_pair(prices, ticker, candidates):
    """Most correlated candidate (daily returns, last year) to trade against `ticker`."""
    rets = prices[[ticker] + candidates].dropna().iloc[-PAIR_LOOKBACK:].pct_change().dropna()
    corr = rets.corr()[ticker].drop(ticker).dropna()
    return (corr.idxmax(), float(corr.max())) if len(corr) else (None, np.nan)


# --------------------------------------------------
# Signals
# --------------------------------------------------
def _crossover_signal(prices, fast_s, slow_s, fast_label, slow_label, up_name, down_name, kind_word):
    df = pd.DataFrame({"Price": prices, "Fast": fast_s, "Slow": slow_s})
    up, down = crossovers(df["Fast"] - df["Slow"])
    last = df.dropna().iloc[-1]
    spread = (last["Fast"] - last["Slow"]) / last["Slow"]

    last_up = up[-1] if up else None
    last_down = down[-1] if down else None
    if last_up and (not last_down or last_up > last_down):
        cross, cross_date = up_name, last_up
    elif last_down:
        cross, cross_date = down_name, last_down
    else:
        cross, cross_date = (f"{fast_label} above {slow_label}" if spread > 0 else f"{fast_label} below {slow_label}"), None

    if abs(spread) < MA_NEUTRAL_BAND:
        signal = NEUTRAL
        why = (f"The {fast_label} ({last['Fast']:,.2f}) and {slow_label} ({last['Slow']:,.2f}) {kind_word} are "
               f"within {abs(spread) * 100:.2f}% of each other, so there is no clear trend yet. "
               "Watch for a decisive crossover.")
    elif spread > 0:
        signal = BULLISH
        why = (f"The {fast_label} is {spread * 100:.1f}% above the {slow_label}"
               + (f", after a {up_name} on {cross_date:%d %b %Y}" if cross == up_name else "")
               + ". Recent prices are stronger than the longer-term average, which points to a positive trend.")
    else:
        signal = BEARISH
        why = (f"The {fast_label} is {abs(spread) * 100:.1f}% below the {slow_label}"
               + (f", after a {down_name} on {cross_date:%d %b %Y}" if cross == down_name else "")
               + ". Recent prices are weaker than the longer-term average, which points to a negative trend.")

    return {
        "kind": "crossover", "signal": signal, "why": why, "data": df,
        "labels": {"Fast": fast_label, "Slow": slow_label},
        "markers": {up_name: up, down_name: down},
        "values": {fast_label: f"₹{last['Fast']:,.2f}", slow_label: f"₹{last['Slow']:,.2f}",
                   "Crossover": cross + (f" ({cross_date:%d %b %Y})" if cross_date is not None else ""),
                   "Trend": signal.title()},
    }


def ma_signal(prices):
    return _crossover_signal(prices, sma(prices, MA_FAST), sma(prices, MA_SLOW),
                             "50-day SMA", "200-day SMA", "Golden Cross", "Death Cross", "moving averages")


def sma_short_signal(prices):
    return _crossover_signal(prices, sma(prices, SMA_SHORT_FAST), sma(prices, SMA_SHORT_SLOW),
                             "7-day SMA", "14-day SMA", "Bullish crossover", "Bearish crossover",
                             "moving averages")


def ema_signal(prices):
    return _crossover_signal(prices, ema(prices, EMA_FAST), ema(prices, EMA_SLOW),
                             "20-day EMA", "50-day EMA", "Bullish crossover", "Bearish crossover",
                             "exponential moving averages")


def _reversal_signal(z, low_text, high_text, mid_text):
    """Shared z-score logic: extreme + turning back, or a recent extreme that has just reverted."""
    cur, prev = z.iloc[-1], z.iloc[-2]
    recent = z.iloc[-LOOKBACK - 1:-1]
    if cur <= -Z_ENTRY and cur > prev:
        return BULLISH, low_text["turning"]
    if cur <= -Z_ENTRY:
        return NEUTRAL, low_text["falling"]
    if cur >= Z_ENTRY and cur < prev:
        return BEARISH, high_text["turning"]
    if cur >= Z_ENTRY:
        return NEUTRAL, high_text["rising"]
    if (recent <= -Z_ENTRY).any() and cur > prev:
        return BULLISH, low_text["reverted"]
    if (recent >= Z_ENTRY).any() and cur < prev:
        return BEARISH, high_text["reverted"]
    return NEUTRAL, mid_text
def rsi_signal(prices):
    r = rsi(prices)
    df = pd.DataFrame({"Price": prices, "RSI": r})
    cur, prev = r.iloc[-1], r.iloc[-2]
    recent = r.iloc[-LOOKBACK - 1:-1]
    zone = "Oversold" if cur < RSI_LOW else "Overbought" if cur > RSI_HIGH else "Neutral zone"

    if cur < RSI_LOW and cur > prev:
        signal, why = BULLISH, (f"RSI is {cur:.1f}, in the oversold zone below {RSI_LOW}, and has started to rise "
                                f"(from {prev:.1f}). Selling pressure appears to be easing, which can precede a rebound.")
    elif cur < RSI_LOW:
        signal, why = NEUTRAL, (f"RSI is {cur:.1f}, oversold, but still falling. There is no reversal yet, "
                                "so the downtrend may continue. Wait for RSI to turn up.")
    elif cur > RSI_HIGH and cur < prev:
        signal, why = BEARISH, (f"RSI is {cur:.1f}, in the overbought zone above {RSI_HIGH}, and has started to fall "
                                f"(from {prev:.1f}). Buying momentum appears to be fading, which can precede a pullback.")
    elif cur > RSI_HIGH:
        signal, why = NEUTRAL, (f"RSI is {cur:.1f}, overbought, but still rising. Momentum is strong and has "
                                "not reversed yet, so there is no clear bearish signal.")
    elif (recent < RSI_LOW).any():
        signal, why = BULLISH, (f"RSI has recovered to {cur:.1f} after being oversold (below {RSI_LOW}) in the last "
                                f"{LOOKBACK} sessions. The bounce out of the oversold zone confirms a potential upturn.")
    elif (recent > RSI_HIGH).any():
        signal, why = BEARISH, (f"RSI has dropped to {cur:.1f} after being overbought (above {RSI_HIGH}) in the last "
                                f"{LOOKBACK} sessions. The move back below {RSI_HIGH} confirms a potential pullback.")
    else:
        signal, why = NEUTRAL, (f"RSI is {cur:.1f}, inside the neutral {RSI_LOW}–{RSI_HIGH} range, so the stock is "
                                "neither overbought nor oversold.")

    return {"kind": "rsi", "signal": signal, "why": why, "data": df, "markers": {},
            "values": {"Current RSI": f"{cur:.1f}", "Previous RSI": f"{prev:.1f}", "Interpretation": zone}}


def macd_signal(prices):
    m = macd(prices)
    df = pd.concat([pd.DataFrame({"Price": prices}), m], axis=1)
    up, down = crossovers(m["Histogram"])
    hist = m["Histogram"]
    cur_m, cur_s, cur_h = m["MACD"].iloc[-1], m["Signal"].iloc[-1], hist.iloc[-1]
    rising = hist.iloc[-1] > hist.iloc[-3]
    recent_dates = set(df.index[-RECENT_CROSS:])
    recent_up = [d for d in up if d in recent_dates]
    recent_down = [d for d in down if d in recent_dates]

    if cur_h > 0 and (recent_up or rising):
        signal = BULLISH
        label = "Bullish Crossover" if recent_up else "Above Signal Line"
        why = (f"The MACD line ({cur_m:.2f}) is above the signal line ({cur_s:.2f})"
               + (f" after crossing above it on {recent_up[-1]:%d %b %Y}" if recent_up else " and the gap is widening")
               + ". Upward momentum is strengthening.")
    elif cur_h < 0 and (recent_down or not rising):
        signal = BEARISH
        label = "Bearish Crossover" if recent_down else "Below Signal Line"
        why = (f"The MACD line ({cur_m:.2f}) is below the signal line ({cur_s:.2f})"
               + (f" after crossing below it on {recent_down[-1]:%d %b %Y}" if recent_down else " and the gap is widening")
               + ". Downward momentum is strengthening.")
    else:
        signal = NEUTRAL
        label = "Momentum fading"
        side = "above" if cur_h > 0 else "below"
        why = (f"The MACD line ({cur_m:.2f}) is {side} the signal line ({cur_s:.2f}), but the histogram is "
               "shrinking, so momentum is fading and the direction is not clear.")

    return {"kind": "macd", "signal": signal, "why": why, "data": df,
            "markers": {"Bullish crossover": up, "Bearish crossover": down},
            "values": {"MACD Line": f"{cur_m:.2f}", "Signal Line": f"{cur_s:.2f}",
                       "Histogram": f"{cur_h:.2f}", "Interpretation": label}}


def mean_reversion_signal(prices):
    df = pd.DataFrame({"Price": prices, "Mean": sma(prices, MR_WINDOW), "Z": zscore(prices, MR_WINDOW)}).dropna()
    z = df["Z"]
    cur = z.iloc[-1]
    last = df.iloc[-1]
    signal, why = _reversal_signal(
        z,
        low_text={
            "turning": f"The price is {abs(cur):.1f} standard deviations below its {MR_WINDOW}-day average and has "
                       "started to rise. Prices this far below their average tend to revert upwards.",
            "falling": f"The price is {abs(cur):.1f} standard deviations below its {MR_WINDOW}-day average but is still "
                       "falling. It is stretched, but there is no reversal yet.",
            "reverted": f"The price was more than {Z_ENTRY:.0f} standard deviations below its average in the last "
                        f"{LOOKBACK} sessions and is now moving back towards it (z = {cur:.2f}), confirming the rebound.",
        },
        high_text={
            "turning": f"The price is {cur:.1f} standard deviations above its {MR_WINDOW}-day average and has "
                       "started to fall. Prices this far above their average tend to revert downwards.",
            "rising": f"The price is {cur:.1f} standard deviations above its {MR_WINDOW}-day average and still "
                      "rising. It is stretched, but there is no reversal yet.",
            "reverted": f"The price was more than {Z_ENTRY:.0f} standard deviations above its average in the last "
                        f"{LOOKBACK} sessions and is now falling back towards it (z = {cur:.2f}), confirming the pullback.",
        },
        mid_text=f"The price is within {Z_ENTRY:.0f} standard deviations of its {MR_WINDOW}-day average "
                 f"(z = {cur:.2f}), so it is not stretched enough for a mean-reversion trade.",
    )
    return {"kind": "zscore", "signal": signal, "why": why, "data": df, "markers": {},
            "values": {"Price": f"₹{last['Price']:,.2f}", f"{MR_WINDOW}-day Mean": f"₹{last['Mean']:,.2f}",
                       "Z-score": f"{cur:.2f}",
                       "Interpretation": "Stretched low" if cur <= -Z_ENTRY else "Stretched high" if cur >= Z_ENTRY
                       else "Near average"}}


def momentum_signal(prices):
    roc = (prices / prices.shift(MOM_WINDOW) - 1) * 100
    df = pd.DataFrame({"Price": prices, "ROC": roc}).dropna()
    cur, before = df["ROC"].iloc[-1], df["ROC"].iloc[-1 - LOOKBACK]
    pace = "and accelerating" if abs(cur) > abs(before) else "but slowing"

    if cur > MOM_THRESHOLD:
        signal = BULLISH
        why = (f"The stock has risen {cur:.1f}% over the last {MOM_WINDOW} trading days (about 3 months), {pace}. "
               "Stocks with strong recent gains tend to keep outperforming in the short term.")
    elif cur < -MOM_THRESHOLD:
        signal = BEARISH
        why = (f"The stock has fallen {abs(cur):.1f}% over the last {MOM_WINDOW} trading days (about 3 months), "
               f"{pace}. Weak recent performance tends to persist in the short term.")
    else:
        signal = NEUTRAL
        why = (f"The {MOM_WINDOW}-day change is {cur:+.1f}%, inside the ±{MOM_THRESHOLD:.0f}% band, so there is "
               "no clear momentum in either direction.")

    return {"kind": "momentum", "signal": signal, "why": why, "data": df, "markers": {},
            "values": {f"{MOM_WINDOW}-day Return": f"{cur:+.2f}%", f"{LOOKBACK} sessions ago": f"{before:+.2f}%",
                       "Threshold": f"±{MOM_THRESHOLD:.0f}%", "Trend": signal.title()}}


def stat_arb_signal(prices, pair_prices, pair_name):
    """Pairs trade: z-score of the log-price spread against the most correlated sector peer."""
    joint = pd.DataFrame({"Price": prices, "Pair": pair_prices}).dropna()
    est = np.log(joint.iloc[-PAIR_LOOKBACK:])
    beta, alpha = np.polyfit(est["Pair"], est["Price"], 1)
    spread = np.log(joint["Price"]) - (alpha + beta * np.log(joint["Pair"]))
    df = joint.assign(Spread=spread, Z=zscore(spread, PAIR_Z_WINDOW)).dropna()
    coint_p = float(coint(est["Price"], est["Pair"])[1])

    cur = df["Z"].iloc[-1]
    signal, why = _reversal_signal(
        df["Z"],
        low_text={
            "turning": f"The stock is {abs(cur):.1f} standard deviations cheap relative to {pair_name} and the gap "
                       "has started to close. Pairs trading expects it to catch up with its peer.",
            "falling": f"The stock is {abs(cur):.1f} standard deviations cheap relative to {pair_name}, but the gap "
                       "is still widening. Wait for it to start closing.",
            "reverted": f"The stock was more than {Z_ENTRY:.0f} standard deviations cheap relative to {pair_name} in "
                        f"the last {LOOKBACK} sessions and is now catching up (z = {cur:.2f}).",
        },
        high_text={
            "turning": f"The stock is {cur:.1f} standard deviations expensive relative to {pair_name} and the gap "
                       "has started to close. Pairs trading expects it to fall back towards its peer.",
            "rising": f"The stock is {cur:.1f} standard deviations expensive relative to {pair_name}, and the gap "
                      "is still widening. Wait for it to start closing.",
            "reverted": f"The stock was more than {Z_ENTRY:.0f} standard deviations expensive relative to "
                        f"{pair_name} in the last {LOOKBACK} sessions and is now falling back (z = {cur:.2f}).",
        },
        mid_text=f"The price gap with {pair_name} is within {Z_ENTRY:.0f} standard deviations of normal "
                 f"(z = {cur:.2f}), so there is no pairs-trading opportunity right now.",
    )
    if coint_p >= COINT_PVALUE:
        why += (f" Note: the pair is not cointegrated over the last year (p = {coint_p:.2f}), so the price gap "
                "may not reliably close.")

    return {"kind": "pairs", "signal": signal, "why": why, "data": df, "markers": {}, "pair": pair_name,
            "values": {"Pair": pair_name, "Hedge Ratio": f"{beta:.2f}", "Spread Z-score": f"{cur:.2f}",
                       "Cointegration p-value": f"{coint_p:.4f}"}}


SIGNAL_FUNCS = {
    SMA_SHORT_STRATEGY: sma_short_signal,
    SMA_STRATEGY: ma_signal,
    EMA_STRATEGY: ema_signal,
    RSI_STRATEGY: rsi_signal,
    MACD_STRATEGY: macd_signal,
    MEAN_REV_STRATEGY: mean_reversion_signal,
    MOMENTUM_STRATEGY: momentum_signal,
}


def analyse(prices, strategy, pair_prices=None, pair_name=None):
    prices = prices.dropna()
    if strategy == STAT_ARB_STRATEGY:
        return stat_arb_signal(prices, pair_prices.dropna(), pair_name)
    return SIGNAL_FUNCS[strategy](prices)
