# INVESTA – Think | Analyse | Invest

Student financial intelligence platform (NMIMS Bengaluru), built on
[JOS-RE/Financial-analytics](https://github.com/JOS-RE/Financial-analytics) with the same data source
(Yahoo Finance via `yfinance`). The earlier FINA version is kept on the `fina-v1` branch.

## Run

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/streamlit run app.py
```

Open http://localhost:8501.

## Features

- **Research universe:** 10 sectors of NSE companies from `Sector Summary.md`; Banking has 16 banks
  (`utils/constants.py`).
- **Left navigation**, one entry per module: Home, Fundamental Analysis, Portfolio and Asset
  Allocation, Technical Analysis, Algo Trading, GARCH Volatility, VAR / VECM.
- **Options panel at the top of every module** with the Sector → Company selection and the module's
  own inputs. The selection persists across pages.
- **One tab per selected company** on Fundamental Analysis, Technical Analysis, Algo Trading and GARCH.
- **Technical Analysis:** SMA (7,14), EMA (20,50), RSI (14, 30–70), MACD (12,26,9) with a
  Bullish / Bearish / Neutral signal (`models/technical.py`).
- **Algo Trading:** Moving Average Crossover (50/200 SMA), Mean Reversion (20-day z-score),
  Momentum (63-day rate of change) and Statistical Arbitrage (pairs trading), each backtested
  Long-Only, Short-Only and Long-Short against Buy & Hold (`models/algo_trading.py`).
- **GARCH:** rolling volatility, ARCH-LM, ARCH(1..n) with recommendation, GARCH(1,1), persistence
  and MSPE comparison (`models/garch.py`).
- **VAR / VECM:** interactive IRF grid and FEVD as stacked bars.
- **INVESTA design:** dark violet glass cards, theme in `.streamlit/config.toml`, styling in
  `utils/theme.py`, chart styling in `utils/plotting.py`.

## Structure

```
app.py                 router: page config, logo, left navigation
views/                 one file per module (+ 0_Home.py); not named pages/ so Streamlit does not auto-build its old sidebar
models/                analytics (portfolio, algo trading, GARCH, VAR/VECM, fundamentals)
utils/                 constants, data loading, shared selection bar
assets/                INVESTA logo and icon, NMIMS logo
```
