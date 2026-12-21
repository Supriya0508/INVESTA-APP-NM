import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from utils.data_loader import get_company_prices, get_returns, show_data_notes
from utils.plotting import style, line_chart, show_chart, PURPLE, BLUE, DEEP_PURPLE, PURPLE_FILL
from utils.theme import card
from utils.selection import options_panel, selection_row, require_selection
from models.garch import arch_lm_test, evaluate_model, recommend_arch, best_models, LM_LAGS, LB_LAGS

ARCH_ORDERS = [1, 2, 3, 4, 5, 10]
SIG_LEVELS = {"1%": 0.01, "5%": 0.05, "10%": 0.10}
ROLLING_WINDOW = 20
PASS_BG, FAIL_BG, BEST_BG = "rgba(67,160,71,0.18)", "rgba(224,82,82,0.18)", "rgba(123,104,200,0.22)"
CARD_HEIGHT = 120   # GARCH parameter and diagnostic cards share one height


@st.cache_data(show_spinner="Estimating ARCH and GARCH models…")
def run_models(returns, max_order, sig):
    arch_models = [evaluate_model(returns, p, 0, sig) for p in range(1, max_order + 1)]
    garch = evaluate_model(returns, 1, 1, sig)
    return arch_models, garch


# ==================================================
# ================= FORMATTERS =====================
# ==================================================
def fmt(x, dp=4):
    return "N/A" if x is None or pd.isna(x) else f"{x:,.{dp}f}"


def fmt_p(p):
    """P-values to 4 decimals; values that round to zero are shown as < 0.0001."""
    if p is None or pd.isna(p):
        return "N/A"
    return "< 0.0001" if p < 0.00005 else f"{p:.4f}"


def yes_no(ok):
    return "✅ Pass" if ok else "❌ Fail"


def colour_cells(df, rules):
    styler = df.style
    for col, fn in rules.items():
        styler = styler.map(fn, subset=[col])
    return styler


def good_bad(good_words):
    return lambda v: f"background-color:{PASS_BG}" if any(w in str(v) for w in good_words) else f"background-color:{FAIL_BG}"


# ==================================================
# ============= EXPANDABLE TABLES ==================
# ==================================================
def params_table(model):
    df = model["params"].copy()
    df["Estimate"] = df["Estimate"].map(lambda v: f"{v:.4f}")
    df["Std. Error"] = df["Std. Error"].map(lambda v: f"{v:.4f}")
    df["P-Value"] = df["P-Value"].map(fmt_p)
    st.dataframe(colour_cells(df, {"Significant": good_bad(["Yes"])}), hide_index=True, width="stretch")


def diagnostics_table(model, sig):
    df = pd.DataFrame([
        ["Log Likelihood", fmt(model["loglik"], 2), "", ""],
        ["AIC", fmt(model["aic"], 2), "", ""],
        ["BIC", fmt(model["bic"], 2), "", ""],
        [f"ARCH-LM on standardised residuals ({LM_LAGS} lags)", fmt_p(model["lm_p"]),
         yes_no(model["lm_p"] >= sig), "No remaining ARCH effects"],
        [f"Ljung-Box on standardised residuals ({LB_LAGS} lags)", fmt_p(model["lb_p"]),
         yes_no(model["lb_p"] >= sig), "No autocorrelation in residuals"],
        [f"Ljung-Box on squared standardised residuals ({LB_LAGS} lags)", fmt_p(model["lb2_p"]),
         yes_no(model["lb2_p"] >= sig), "Volatility clustering captured"],
    ], columns=["Diagnostic", "Value / P-Value", "Result", "Pass means"])
    rule = lambda v: "" if not v else (f"background-color:{PASS_BG}" if "Pass" in v else f"background-color:{FAIL_BG}")
    st.dataframe(colour_cells(df, {"Result": rule}), hide_index=True, width="stretch")


def risk_table(model):
    rows = [
        ["Volatility Persistence", f"{model['persistence'] * 100:.2f}%"],
        ["Long-Run Variance", fmt(model["long_run_var"])],
    ]
    if model["q"]:
        rows.append(["Volatility Half-Life", "N/A" if pd.isna(model["half_life"]) else f"{model['half_life']:.1f} days"])
    rows += [
        ["Forecast MSPE (out-of-sample)", fmt(model["mspe"])],
        ["Forecast RMSE (out-of-sample)", fmt(model["rmse"])],
        ["Forecast MAE (out-of-sample)", fmt(model["mae"])],
        ["95% VaR (1-day)", f"{model['var95']:.2f}%"],
        ["99% VaR (1-day)", f"{model['var99']:.2f}%"],
        ["VaR Breaches (95% / 99%)",
         f"{model['breaches_95']} / {model['breaches_99']} of {model['test_days']} days "
         f"(expected ≈ {model['test_days'] * 0.05:.0f} / {model['test_days'] * 0.01:.0f})"],
    ]
    st.dataframe(pd.DataFrame(rows, columns=["Risk Metric", "Result"]), hide_index=True, width="stretch")


# ==================================================
# ================= PAGE SETUP =====================
# ==================================================
st.title("🌪 GARCH Volatility")
st.caption("Workflow: Daily Returns → Rolling Volatility → ARCH Estimation → GARCH(1,1) → Model Comparison")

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

    max_order = c3.selectbox("Maximum ARCH Order", ARCH_ORDERS, index=ARCH_ORDERS.index(5))
    sig_label = c4.selectbox("Significance Level", list(SIG_LEVELS), index=1)

require_selection(sector, selected_banks, 1)
sig = SIG_LEVELS[sig_label]

# ==================================================
# ================= DATA ===========================
# ==================================================
prices, missing = get_company_prices(selected_banks, start_date, end_date)
show_data_notes(prices, missing, start_date)

if prices is None or prices.empty:
    st.error("No price data available for the selected inputs.")
    st.stop()

returns = get_returns(prices)

# ==================================================
# =============== DAILY RETURNS ====================
# ==================================================
st.subheader("📊 Daily Returns")
show_chart(line_chart(returns * 100, y_title="Daily return (%)", y_suffix="%", hover_fmt=".2f"))

# ==================================================
# ============ 1. ROLLING VOLATILITY ===============
# ==================================================
st.subheader("1. Rolling Volatility")
st.caption(f"{ROLLING_WINDOW}-day rolling standard deviation of daily returns. Spikes and calm periods show "
           "that volatility changes over time, which is why ARCH/GARCH modelling is needed.")
rolling = returns.rolling(ROLLING_WINDOW).std().dropna() * 100
show_chart(line_chart(rolling, y_title="Rolling volatility (% per day)", y_suffix="%", hover_fmt=".2f"))

# ---------------- ARCH-LM test (expandable) ----------------
lm_rows = []
for company in returns.columns:
    t = arch_lm_test(returns[company])
    lm_rows.append({
        "Organisation": company,
        "F-Statistic": f"{t['F-Statistic']:.4f}",
        "P-Value": fmt_p(t["P-Value"]),
        "Conclusion": "ARCH Effects Present" if t["P-Value"] < sig else "Insufficient Evidence of ARCH Effects",
    })
lm_df = pd.DataFrame(lm_rows)
n_present = (lm_df["Conclusion"] == "ARCH Effects Present").sum()
st.markdown(f"**ARCH-LM test:** ARCH effects are present for **{n_present} of {len(lm_df)}** selected "
            f"organisation(s) at the {sig_label} level.")
with st.expander(f"ARCH Heteroskedasticity Test (ARCH-LM, {LM_LAGS} lags) – table"):
    st.dataframe(colour_cells(lm_df, {"Conclusion": good_bad(["Present"])}), hide_index=True, width="stretch")
    st.markdown(
        f"- **P-value < {sig}:** ARCH effects are present. Proceed with ARCH/GARCH modelling.\n"
        f"- **P-value ≥ {sig}:** Insufficient evidence of ARCH effects; volatility modelling may not be needed."
    )

# ==================================================
# ============ PER-COMPANY MODELS ==================
# ==================================================
st.subheader("ARCH / GARCH Results by Organisation")

for tab, company in zip(st.tabs(list(returns.columns)), returns.columns):
    with tab:
        r = returns[company].dropna()
        if len(r) < 250:
            st.warning("At least one year of data is needed for ARCH/GARCH estimation.")
            continue

        arch_models, garch = run_models(r, max_order, sig)
        best, reasons = recommend_arch(arch_models)
        all_models = arch_models + [garch]
        k = company.replace(" ", "_")

        # ---------------- 2. ARCH Model Estimation ----------------
        st.markdown(f"### 2. ARCH Model Estimation – ARCH(1) to ARCH({max_order})")

        names = [m["name"] for m in arch_models]
        fig = go.Figure()
        fig.add_scatter(x=names, y=[m["aic"] for m in arch_models], mode="lines+markers", name="AIC",
                        line=dict(color=BLUE, width=2), marker=dict(size=8),
                        hovertemplate="%{x}<br>AIC %{y:,.2f}<extra></extra>")
        fig.add_scatter(x=names, y=[m["bic"] for m in arch_models], mode="lines+markers", name="BIC",
                        line=dict(color=PURPLE, width=2), marker=dict(size=8),
                        hovertemplate="%{x}<br>BIC %{y:,.2f}<extra></extra>")
        fig.add_vrect(x0=names.index(best["name"]) - 0.3, x1=names.index(best["name"]) + 0.3,
                      fillcolor=PURPLE_FILL, line_width=0)
        fig.add_annotation(x=best["name"], y=max(best["aic"], best["bic"]), yshift=25, showarrow=False,
                           text=f"🏆 Recommended: {best['name']}", font=dict(color=DEEP_PURPLE, size=14))
        show_chart(style(fig, "ARCH Model Selection – AIC & BIC (lower values are preferred)", "Value",
                              height=420, hovermode="x unified"), key=f"ic_{k}")

        with st.expander("ARCH model comparison – table"):
            est = pd.DataFrame([{
                "Model": m["name"],
                "AIC": f"{m['aic']:,.2f}",
                "BIC": f"{m['bic']:,.2f}",
                "Significant ARCH Terms": f"{m['n_sig_arch']} of {m['p']}",
                "Highest-order Term": "Significant" if m["highest_sig"] else "Insignificant",
                "Joint Significance (p)": fmt_p(m["joint_p"]),
                "Residual Diagnostics": yes_no(m["resid_ok"]),
                "Status": ("🏆 Recommended" if m is best else "Evaluated") if m["converged"] else "Not converged",
            } for m in arch_models])
            st.dataframe(colour_cells(est, {
                "Highest-order Term": lambda v: f"background-color:{PASS_BG}" if v == "Significant" else f"background-color:{FAIL_BG}",
                "Residual Diagnostics": good_bad(["Pass"]),
                "Status": lambda v: f"background-color:{BEST_BG};font-weight:600" if "Recommended" in v else "",
            }), hide_index=True, width="stretch")

        for m in arch_models:
            with st.expander(f"▼ {m['name']} – Full Model Results"):
                st.markdown("**Estimated Parameters**")
                params_table(m)
                st.markdown("**Model Diagnostics**")
                diagnostics_table(m, sig)
                st.markdown("**Risk Assessment**")
                risk_table(m)

        # ---------------- ARCH Model Selection ----------------
        with card():
            st.markdown(f"#### 🏆 Recommended ARCH Specification: {best['name']}")
            st.markdown("**Reason:**\n" + "\n".join(f"- {x}" for x in reasons))
            st.success(
                f"**Next Step: Proceed to GARCH(1,1)** to investigate whether adding lagged conditional "
                f"variance improves volatility modelling beyond {best['name']}."
            )

        # ---------------- 3. GARCH(1,1) ----------------
        st.markdown("### 3. GARCH(1,1) Estimation")
        p = garch["params"].set_index("Parameter")
        cols = st.columns(len(p))
        for col, (name, row) in zip(cols, p.iterrows()):
            with card(col, height=CARD_HEIGHT):
                st.metric(name, f"{row['Estimate']:.4f}", f"p = {fmt_p(row['P-Value'])}",
                          delta_color="normal" if row["P-Value"] < sig else "off")
        cols = st.columns(5)
        cards = [
            ("Log Likelihood", fmt(garch["loglik"], 2)),
            ("AIC", fmt(garch["aic"], 2)),
            ("BIC", fmt(garch["bic"], 2)),
            ("Convergence", "Converged" if garch["converged"] else "Not converged"),
            ("Stationarity (α + β)", f"{garch['persistence']:.4f} {'✅' if garch['stationary'] else '❌'}"),
        ]
        for col, (label, value) in zip(cols, cards):
            with card(col, height=CARD_HEIGHT):
                st.metric(label, value)
        st.latex(rf"\sigma_t^2 = {p.loc['ω', 'Estimate']:.4f} + {p.loc['α1', 'Estimate']:.4f}\,\varepsilon_{{t-1}}^2"
                 rf" + {p.loc['β1', 'Estimate']:.4f}\,\sigma_{{t-1}}^2")

        # ---------------- GARCH Conditional Volatility ----------------
        vol = garch["cond_vol"]
        fig = go.Figure()
        fig.add_scatter(x=vol.index, y=vol.values, mode="lines", name="Conditional Volatility",
                        line=dict(color=PURPLE, width=1.6), fill="tozeroy",
                        fillcolor=PURPLE_FILL, hovertemplate="%{y:.3f}%")
        show_chart(style(fig, f"Estimated Conditional Volatility – {company}",
                              y_title="Volatility (% per day)", y_suffix="%", legend=False), key=f"vol_{k}")

        level = "high" if garch["persistence"] > 0.9 else "moderate" if garch["persistence"] > 0.7 else "low"
        hl = garch["half_life"]
        st.info(
            f"GARCH(1,1) indicates **{level} volatility persistence** ({garch['persistence'] * 100:.2f}%). "
            + (f"A volatility shock takes about **{hl:.0f} trading days** to decay by half, so market shocks "
               "have a prolonged influence on conditional volatility. " if pd.notna(hl) else "")
            + f"The model's 1-day VaR estimates ({garch['var95']:.2f}% at 95%, {garch['var99']:.2f}% at 99%) "
              "indicate the potential downside market exposure."
        )

        with st.expander("GARCH(1,1) – parameters, diagnostics and risk tables"):
            st.markdown("**Estimated Parameters**")
            params_table(garch)
            st.markdown("**Model Diagnostics**")
            diagnostics_table(garch, sig)
            st.markdown("**Risk Assessment**")
            risk_table(garch)

        # ---------------- 4. Volatility Persistence Comparison ----------------
        st.markdown("### 4. Volatility Persistence Across Models")
        pers = [m["persistence"] * 100 for m in all_models]
        fig = go.Figure(go.Bar(
            x=pers, y=[m["name"] for m in all_models], orientation="h",
            marker_color=[PURPLE if m["q"] else BLUE for m in all_models], opacity=0.85,
            text=[f"{v:.1f}%" for v in pers], textposition="outside",
            hovertemplate="%{y}<br>Persistence: %{x:.2f}%<extra></extra>",
        ))
        fig.update_xaxes(range=[0, 105], ticksuffix="%", title="Persistence")
        fig.update_yaxes(autorange="reversed")
        show_chart(style(fig, "Persistence = sum of ARCH coefficients (ARCH) or α + β (GARCH)",
                              height=max(300, 55 * len(all_models)), hovermode="closest", legend=False),
                        key=f"pers_{k}")
        st.caption("GARCH adds lagged variance (β), so past volatility keeps influencing future volatility. "
                   "That is why its persistence is usually much higher than any ARCH model's.")

        # ---------------- 5. MSPE Comparison ----------------
        st.markdown("### 5. Volatility Forecast Accuracy – Model Comparison")
        by_ic, by_fc = best_models(all_models)
        mspe = [m["mspe"] for m in all_models]
        fig = go.Figure(go.Bar(
            x=[m["name"] for m in all_models], y=mspe,
            marker_color=[DEEP_PURPLE if m is by_fc else BLUE for m in all_models], opacity=0.85,
            text=[f"{v:.4f}" for v in mspe], textposition="outside",
            hovertemplate="%{x}<br>MSPE: %{y:.4f}<extra></extra>",
        ))
        lo, hi = min(mspe), max(mspe)
        fig.update_yaxes(range=[max(0, lo - (hi - lo) * 1.5), hi + (hi - lo) * 0.6 + 1e-9])
        show_chart(style(fig, "Out-of-sample MSPE (mean squared prediction error, lower is better) · "
                         "dark purple = most accurate", "MSPE", height=380, hovermode="closest", legend=False),
                   key=f"mspe_{k}")

        c1, c2 = st.columns(2)
        with card(c1):
            st.markdown(f"**Best by information criteria (BIC):** {by_ic['name']}")
            st.caption("Best balance of in-sample fit and model complexity.")
        with card(c2):
            st.markdown(f"**Best by out-of-sample forecast (MSPE):** {by_fc['name']}")
            st.caption("Most accurate 1-day variance forecasts over the last 20% of the sample.")

        with st.expander("Final model comparison – table"):
            comp = pd.DataFrame([{
                "Model": m["name"], "AIC": m["aic"], "BIC": m["bic"],
                "Forecast MSPE": m["mspe"], "Forecast MAE": m["mae"],
            } for m in all_models])
            st.dataframe(
                comp.style.format({"AIC": "{:,.2f}", "BIC": "{:,.2f}", "Forecast MSPE": "{:.4f}", "Forecast MAE": "{:.4f}"})
                    .highlight_min(subset=["AIC", "BIC"], props=f"background-color:{BEST_BG};font-weight:600")
                    .highlight_min(subset=["Forecast MSPE", "Forecast MAE"], props=f"background-color:{PASS_BG};font-weight:600"),
                hide_index=True, width="stretch",
            )

# ==================================================
# ================= INTERPRETATION =================
# ==================================================
st.markdown("""
### 📌 Interpretation
- Rolling volatility shows calm and turbulent periods, which is why volatility modelling is needed.
- ARCH(1) to ARCH(n) are compared on AIC/BIC, significance and residual diagnostics to pick a parsimonious order.
- **GARCH(1,1)** adds lagged variance, capturing **volatility clustering and persistence** with fewer parameters.
- Information criteria and forecast accuracy measure different things, so they are reported separately.
- These volatility estimates can directly inform **risk-aware trading strategies**.
""")
