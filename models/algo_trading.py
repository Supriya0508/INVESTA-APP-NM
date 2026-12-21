import numpy as np
import pandas as pd

# =====================================================
# ================= INDICATORS ========================
# =====================================================

def SMA(series, window):
    return series.rolling(window).mean()


# =====================================================
# ================= METRICS ===========================
# =====================================================

def compute_metrics(algo_returns, rf=0.065):
    algo_returns = algo_returns.dropna()
    ann_return = ((algo_returns.mean() + 1) ** 252 - 1) * 100
    std_dev = algo_returns.std() * np.sqrt(252) * 100
    sharpe = (ann_return / 100 - rf) / (std_dev / 100)
    return ann_return, std_dev, sharpe


# =====================================================
# =============== SMA STRATEGIES ======================
# =====================================================

def sma_long_only(prices, returns, fast=7, slow=14, rf=0.065):
    df = pd.DataFrame({
        "Price": prices,
        "Returns": returns,
        "SMA_Fast": SMA(prices, fast),
        "SMA_Slow": SMA(prices, slow)
    }).dropna()

    df["Position"] = (df["SMA_Fast"] >= df["SMA_Slow"]).astype(int)
    df["Signal"] = df["Position"].diff().fillna(0)   # ✅ Added
    df["Trade"] = np.where(df["Position"] == 1, "Long", "Cash")
    df["AlgoRet"] = df["Returns"] * df["Position"]

    ann_ret, sd, sharpe = compute_metrics(df["AlgoRet"], rf)
    trades = df["Position"].diff().abs().sum()

    return {
        "Strategy": f"SMA({fast},{slow}) Long-Only",
        "Data": df,
        "AnnualizedReturn": ann_ret,
        "StdDev": sd,
        "SharpeRatio": sharpe,
        "Trades": trades
    }


def sma_short_only(prices, returns, fast=7, slow=14, rf=0.065):
    df = pd.DataFrame({
        "Price": prices,
        "Returns": returns,
        "SMA_Fast": SMA(prices, fast),
        "SMA_Slow": SMA(prices, slow)
    }).dropna()

    df["Position"] = np.where(df["SMA_Fast"] < df["SMA_Slow"], -1, 0)
    df["Signal"] = df["Position"].diff().fillna(0)   # ✅ Added
    df["Trade"] = np.where(df["Position"] == -1, "Short", "Cash")
    df["AlgoRet"] = df["Returns"] * df["Position"]

    ann_ret, sd, sharpe = compute_metrics(df["AlgoRet"], rf)
    trades = df["Position"].diff().abs().sum()

    return {
        "Strategy": f"SMA({fast},{slow}) Short-Only",
        "Data": df,
        "AnnualizedReturn": ann_ret,
        "StdDev": sd,
        "SharpeRatio": sharpe,
        "Trades": trades
    }


def sma_long_short(prices, returns, fast=7, slow=14, rf=0.065):
    df = pd.DataFrame({
        "Price": prices,
        "Returns": returns,
        "SMA_Fast": SMA(prices, fast),
        "SMA_Slow": SMA(prices, slow)
    }).dropna()

    df["Position"] = np.where(df["SMA_Fast"] >= df["SMA_Slow"], 1, -1)
    df["Signal"] = df["Position"].diff().fillna(0)   # ✅ Added
    df["Trade"] = np.where(df["Position"] == 1, "Long", "Short")
    df["AlgoRet"] = df["Returns"] * df["Position"]

    ann_ret, sd, sharpe = compute_metrics(df["AlgoRet"], rf)
    trades = df["Position"].diff().abs().sum() / 2

    return {
        "Strategy": f"SMA({fast},{slow}) Long-Short",
        "Data": df,
        "AnnualizedReturn": ann_ret,
        "StdDev": sd,
        "SharpeRatio": sharpe,
        "Trades": trades
    }


# =====================================================
# ================= RSI STRATEGIES ====================
# =====================================================

def RSI(series, period=14):
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.rolling(period).mean()
    avg_loss = loss.rolling(period).mean()
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))


def rsi_long_only(prices, returns, period=14, oversold=30, overbought=70, rf=0.065):
    df = pd.DataFrame({
        "Price": prices,
        "Returns": returns,
        "RSI": RSI(prices, period)
    }).dropna()

    df["Position"] = 0
    for i in range(1, len(df)):
        if df["RSI"].iloc[i] <= oversold:
            df.iloc[i, df.columns.get_loc("Position")] = 1
        elif df["RSI"].iloc[i] >= overbought:
            df.iloc[i, df.columns.get_loc("Position")] = 0
        else:
            df.iloc[i, df.columns.get_loc("Position")] = df["Position"].iloc[i-1]

    df["Signal"] = df["Position"].diff().fillna(0)   # ✅ Added
    df["Trade"] = np.where(df["Position"] == 1, "Long", "Cash")
    df["AlgoRet"] = df["Returns"] * df["Position"]

    ann_ret, sd, sharpe = compute_metrics(df["AlgoRet"], rf)
    trades = df["Position"].diff().abs().sum()

    return {
        "Strategy": f"RSI({period})[{oversold},{overbought}] Long-Only",
        "Data": df,
        "AnnualizedReturn": ann_ret,
        "StdDev": sd,
        "SharpeRatio": sharpe,
        "Trades": trades
    }


def rsi_short_only(prices, returns, period=14, oversold=30, overbought=70, rf=0.065):
    df = pd.DataFrame({
        "Price": prices,
        "Returns": returns,
        "RSI": RSI(prices, period)
    }).dropna()

    df["Position"] = 0
    for i in range(1, len(df)):
        if df["RSI"].iloc[i] >= overbought:
            df.iloc[i, df.columns.get_loc("Position")] = -1
        elif df["RSI"].iloc[i] <= oversold:
            df.iloc[i, df.columns.get_loc("Position")] = 0
        else:
            df.iloc[i, df.columns.get_loc("Position")] = df["Position"].iloc[i-1]

    df["Signal"] = df["Position"].diff().fillna(0)   # ✅ Added
    df["Trade"] = np.where(df["Position"] == -1, "Short", "Cash")
    df["AlgoRet"] = df["Returns"] * df["Position"]

    ann_ret, sd, sharpe = compute_metrics(df["AlgoRet"], rf)
    trades = df["Position"].diff().abs().sum()

    return {
        "Strategy": f"RSI({period})[{oversold},{overbought}] Short-Only",
        "Data": df,
        "AnnualizedReturn": ann_ret,
        "StdDev": sd,
        "SharpeRatio": sharpe,
        "Trades": trades
    }


def rsi_long_short(prices, returns, period=14, oversold=30, overbought=70, rf=0.065):
    df = pd.DataFrame({
        "Price": prices,
        "Returns": returns,
        "RSI": RSI(prices, period)
    }).dropna()

    df["Position"] = 0
    for i in range(1, len(df)):
        if df["RSI"].iloc[i] <= oversold:
            df.iloc[i, df.columns.get_loc("Position")] = 1
        elif df["RSI"].iloc[i] >= overbought:
            df.iloc[i, df.columns.get_loc("Position")] = -1
        else:
            df.iloc[i, df.columns.get_loc("Position")] = df["Position"].iloc[i-1]

    df["Signal"] = df["Position"].diff().fillna(0)   # ✅ Added
    df["Trade"] = np.where(
        df["Position"] == 1, "Long",
        np.where(df["Position"] == -1, "Short", "Neutral")
    )
    df["AlgoRet"] = df["Returns"] * df["Position"]

    ann_ret, sd, sharpe = compute_metrics(df["AlgoRet"], rf)
    trades = df["Position"].diff().abs().sum() / 2

    return {
        "Strategy": f"RSI({period})[{oversold},{overbought}] Long-Short",
        "Data": df,
        "AnnualizedReturn": ann_ret,
        "StdDev": sd,
        "SharpeRatio": sharpe,
        "Trades": trades
    }


def custom_triple_sma(prices, returns, rf=0.065):
    sma7 = SMA(prices, 7)
    sma14 = SMA(prices, 14)
    sma21 = SMA(prices, 21)

    df = pd.DataFrame({
        "Price": prices,
        "Returns": returns,
        "SMA7": sma7,
        "SMA14": sma14,
        "SMA21": sma21
    }).dropna()

    df["Position"] = 0
    df["Signal"] = 0   # ✅ Numeric signal added

    for i in range(1, len(df)):
        prev_pos = df["Position"].iloc[i - 1]

        if (
            df["SMA7"].iloc[i] > df["SMA14"].iloc[i]
            and df["SMA14"].iloc[i] > df["SMA21"].iloc[i]
            and prev_pos == 0
        ):
            df.iloc[i, df.columns.get_loc("Position")] = 1
            df.iloc[i, df.columns.get_loc("Signal")] = 1   # Entry

        elif (
            df["SMA14"].iloc[i] < df["SMA21"].iloc[i]
            and prev_pos == 1
        ):
            df.iloc[i, df.columns.get_loc("Position")] = 0
            df.iloc[i, df.columns.get_loc("Signal")] = -1  # Exit

        else:
            df.iloc[i, df.columns.get_loc("Position")] = prev_pos

    df["Trade"] = np.where(df["Position"] == 1, "Long", "Cash")
    df["AlgoRet"] = df["Returns"] * df["Position"]

    ann_ret, sd, sharpe = compute_metrics(df["AlgoRet"], rf)
    trades = (df["Signal"] != 0).sum()

    return {
        "Strategy": "Custom Triple SMA (7,14,21)",
        "Data": df,
        "AnnualizedReturn": ann_ret,
        "StdDev": sd,
        "SharpeRatio": sharpe,
        "Trades": trades
    }


# =====================================================
# ====== BACKTESTS FOR THE ALGO TRADING PAGE ==========
# =====================================================
# Moving Average Crossover (50/200 SMA), Mean Reversion, Momentum and Statistical
# Arbitrage, each run as Long-Only, Short-Only and Long-Short. Positions are decided at
# the close and earn the NEXT day's return, so there is no look-ahead bias.
from models.technical import (  # noqa: E402
    sma, zscore, SMA_STRATEGY, MEAN_REV_STRATEGY, MOMENTUM_STRATEGY, STAT_ARB_STRATEGY,
    MA_FAST, MA_SLOW, MR_WINDOW, Z_ENTRY, MOM_WINDOW, MOM_THRESHOLD, PAIR_LOOKBACK, PAIR_Z_WINDOW,
)

VARIANTS = ["Long-Only", "Short-Only", "Long-Short"]


def _revert_positions(z, entry=Z_ENTRY):
    """Enter long at z <= -entry and short at z >= +entry; exit when z crosses back through 0."""
    pos = np.zeros(len(z))
    state = 0
    for i, v in enumerate(z):
        if np.isnan(v):
            state = 0
        elif state == 0:
            state = 1 if v <= -entry else -1 if v >= entry else 0
        elif state == 1 and v >= 0:
            state = 0
        elif state == -1 and v <= 0:
            state = 0
        pos[i] = state
    return pd.Series(pos, index=z.index)


def _backtest(df, raw_position, label, variant, rf, overlays, indicator, strategy_returns=None):
    pos = raw_position.copy()
    if variant == "Long-Only":
        pos = pos.clip(lower=0)
    elif variant == "Short-Only":
        pos = pos.clip(upper=0)

    df = df.copy()
    df["Position"] = pos
    base = df["Returns"] if strategy_returns is None else strategy_returns
    df["AlgoRet"] = base * df["Position"].shift(1).fillna(0)
    change = df["Position"].diff().fillna(df["Position"])
    df["Signal"] = np.sign(change)                       # +1 buy / cover, -1 sell / short
    df["Trade"] = np.where(df["Position"] > 0, "Long", np.where(df["Position"] < 0, "Short", "Cash"))

    ann_ret, sd, sharpe = compute_metrics(df["AlgoRet"], rf)
    return {
        "Strategy": f"{label} {variant}",
        "Data": df,
        "AnnualizedReturn": ann_ret,
        "StdDev": sd,
        "SharpeRatio": sharpe,
        "Trades": int((change != 0).sum()),
        "Overlays": overlays,
        "Indicator": indicator,
    }


def run_algo_strategy(strategy, prices, rf=0.065, pair_prices=None, pair_name=None):
    """Three variants (Long-Only, Short-Only, Long-Short) of one Algo Trading strategy."""
    prices = prices.dropna()
    returns = prices.pct_change()

    if strategy == SMA_STRATEGY:
        df = pd.DataFrame({"Price": prices, "Returns": returns,
                           "SMA50": sma(prices, MA_FAST), "SMA200": sma(prices, MA_SLOW)}).dropna()
        raw = pd.Series(np.where(df["SMA50"] >= df["SMA200"], 1, -1), index=df.index)
        label, overlays, indicator, strat_ret = "SMA(50,200)", ["SMA50", "SMA200"], None, None

    elif strategy == MEAN_REV_STRATEGY:
        df = pd.DataFrame({"Price": prices, "Returns": returns, "Mean20": sma(prices, MR_WINDOW),
                           "Z-score": zscore(prices, MR_WINDOW)}).dropna()
        raw = _revert_positions(df["Z-score"])
        label, overlays, strat_ret = f"Mean Reversion ({MR_WINDOW}d)", ["Mean20"], None
        indicator = {"column": "Z-score", "levels": [(Z_ENTRY, f"+{Z_ENTRY:.0f}σ short"),
                                                     (-Z_ENTRY, f"−{Z_ENTRY:.0f}σ long"), (0, "exit")]}

    elif strategy == MOMENTUM_STRATEGY:
        roc = (prices / prices.shift(MOM_WINDOW) - 1) * 100
        df = pd.DataFrame({"Price": prices, "Returns": returns, f"{MOM_WINDOW}-day Return (%)": roc}).dropna()
        col = f"{MOM_WINDOW}-day Return (%)"
        raw = pd.Series(np.where(df[col] > MOM_THRESHOLD, 1, np.where(df[col] < -MOM_THRESHOLD, -1, 0)),
                        index=df.index)
        label, overlays, strat_ret = f"Momentum ({MOM_WINDOW}d)", [], None
        indicator = {"column": col, "levels": [(MOM_THRESHOLD, f"+{MOM_THRESHOLD:.0f}% long"),
                                               (-MOM_THRESHOLD, f"−{MOM_THRESHOLD:.0f}% short")]}

    elif strategy == STAT_ARB_STRATEGY:
        joint = pd.DataFrame({"Price": prices, "Pair": pair_prices}).dropna()
        logs = np.log(joint)
        # Rolling hedge ratio estimated only on past data (no look-ahead)
        beta = (logs["Price"].rolling(PAIR_LOOKBACK).cov(logs["Pair"])
                / logs["Pair"].rolling(PAIR_LOOKBACK).var())
        alpha = logs["Price"].rolling(PAIR_LOOKBACK).mean() - beta * logs["Pair"].rolling(PAIR_LOOKBACK).mean()
        spread = logs["Price"] - (alpha + beta * logs["Pair"])
        df = joint.assign(Returns=joint["Price"].pct_change(), PairReturns=joint["Pair"].pct_change(),
                          Beta=beta, **{"Spread Z-score": zscore(spread, PAIR_Z_WINDOW)}).dropna()
        raw = _revert_positions(df["Spread Z-score"])
        # Pair trade: long the stock / short beta × peer (or the reverse)
        strat_ret = df["Returns"] - df["Beta"].shift(1) * df["PairReturns"]
        label, overlays = f"Pairs vs {pair_name}", []
        indicator = {"column": "Spread Z-score", "levels": [(Z_ENTRY, f"+{Z_ENTRY:.0f}σ short spread"),
                                                            (-Z_ENTRY, f"−{Z_ENTRY:.0f}σ long spread"),
                                                            (0, "exit")]}
    else:
        raise ValueError(f"Unknown Algo Trading strategy: {strategy}")

    return [_backtest(df, raw, label, v, rf, overlays, indicator, strat_ret) for v in VARIANTS]
