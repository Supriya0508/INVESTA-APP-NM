import streamlit as st
import pandas as pd
from plotly.subplots import make_subplots

from utils.plotting import show_chart, line_chart, PALETTE, PURPLE, PURPLE_FILL, GREY, GRID, FONT_SIZE

from utils.data_loader import get_company_prices, get_returns, show_data_notes
from utils.selection import options_panel, selection_row, require_selection
from models.var_vecm import fit_var, johansen_test, fit_vecm

# ==================================================
# ================= PAGE SETUP =====================
# ==================================================
st.title("🔗 VAR / VECM – Inter-Company Dynamics")

# ==================================================
# ================= OPTIONS PANEL ==================
# ==================================================
with options_panel():
    sector, selected_banks = selection_row()

    c1, c2, c3 = st.columns(3)

    start_date = c1.date_input(
        "Start Date",
        value=pd.to_datetime("2018-01-01")
    )
    end_date = c2.date_input("End Date")

    model_type = c3.radio(
        "Model Type",
        ["VAR", "VECM"],
        horizontal=True
    )

    c4, c5, c6 = st.columns(3)

    max_lags = c4.slider(
        "Maximum Lag Order",
        min_value=1,
        max_value=10,
        value=5
    )

    lag_criterion = c5.selectbox(
        "Lag Selection Criterion",
        ["aic", "bic", "hqic"]
    )

    irf_horizon = c6.slider(
        "IRF Horizon (Periods)",
        min_value=5,
        max_value=20,
        value=10
    )

require_selection(sector, selected_banks, 2)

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
# ================= RETURNS PLOT ===================
# ==================================================
st.subheader("📊 Daily Returns")

show_chart(line_chart(returns * 100, y_title="Daily return (%)", y_suffix="%", hover_fmt=".2f"), key="var_returns")

# ==================================================
# ======================= VAR ======================
# ==================================================
if model_type == "VAR":

    st.subheader("Vector Autoregression (VAR)")

    var_results = fit_var(
        returns,
        maxlags=max_lags,
        ic=lag_criterion
    )

    col1, col2 = st.columns(2)
    col1.metric("Selected Lag Order", var_results.k_ar)
    col2.metric(
        f"{lag_criterion.upper()}",
        round(getattr(var_results, lag_criterion), 2)
    )

    # ---------------- Stability ----------------
    st.markdown("### 🔍 Model Stability")

    if var_results.k_ar == 0:
        st.info(
            f"The {lag_criterion.upper()} criterion selected lag order 0: past returns of these "
            "companies do not help predict each other's returns. There is no VAR dynamic to "
            "test for stability or to trace with impulse responses. Try another criterion, a "
            "different date range, or other companies."
        )
        st.stop()

    if var_results.is_stable(verbose=False):
        st.success("VAR model is stable (all eigenvalues lie within the unit circle).")
    else:
        st.warning("VAR model may be unstable. Interpret results cautiously.")

    # ---------------- Summary ----------------
    with st.expander("📄 VAR Model Summary"):
        st.text(var_results.summary())

    # ---------------- IRF ----------------
    st.subheader("Impulse Response Functions (IRF)")

    irf = var_results.irf(irf_horizon)

    # Interactive version of irf.plot(orth=False): row = response, column = impulse,
    # with asymptotic 95% confidence bands (same defaults as statsmodels)
    names = list(returns.columns)
    k = len(names)
    resp = irf.irfs
    band = 1.959964 * irf.stderr(orth=False)
    steps = list(range(resp.shape[0]))

    fig = make_subplots(
        rows=k, cols=k, shared_xaxes=True, vertical_spacing=0.08 / max(k - 1, 1) * 2,
        subplot_titles=[f"{names[j]} → {names[i]}" for i in range(k) for j in range(k)],
    )
    for i in range(k):
        for j in range(k):
            row, col, first = i + 1, j + 1, (i == 0 and j == 0)
            upper, lower = resp[:, i, j] + band[:, i, j], resp[:, i, j] - band[:, i, j]
            fig.add_scatter(x=steps, y=upper, mode="lines", line=dict(width=0), showlegend=False,
                            hoverinfo="skip", row=row, col=col)
            fig.add_scatter(x=steps, y=lower, mode="lines", line=dict(width=0), fill="tonexty",
                            fillcolor=PURPLE_FILL, name="95% band", showlegend=first,
                            legendgroup="band", hoverinfo="skip", row=row, col=col)
            fig.add_scatter(x=steps, y=resp[:, i, j], mode="lines+markers", name="Response",
                            line=dict(color=PURPLE, width=2), marker=dict(size=4),
                            showlegend=first, legendgroup="resp",
                            customdata=list(zip(upper, lower)),
                            hovertemplate=(f"Shock: {names[j]}<br>Response: {names[i]}<br>Period %{{x}}"
                                           "<br>Response: %{y:.5f}<br>95% band: %{customdata[1]:.5f} "
                                           "to %{customdata[0]:.5f}<extra></extra>"),
                            row=row, col=col)
            fig.add_hline(y=0, line_color=GREY, line_width=1, row=row, col=col)
    fig.update_annotations(font_size=FONT_SIZE - 1)
    fig.update_xaxes(title_text="Periods", row=k)
    fig.update_layout(height=max(420, 260 * k), hovermode="closest",
                      
                      margin=dict(l=14, r=14, t=44, b=14),
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", x=1, xanchor="right"))
    fig.update_xaxes(gridcolor=GRID)
    fig.update_yaxes(gridcolor=GRID)
    show_chart(fig, key="var_irf")
    st.caption("Each panel shows how a one-unit shock to the first company's returns (left of the arrow) "
               "affects the second company's returns over the following periods. Shaded area: 95% band.")

    st.markdown("""
    **Interpretation:**  
    Impulse Response Functions illustrate how shocks to one company’s returns
    propagate through the other selected companies over time, capturing
    short-run interdependencies.
    """)

    # ---------------- FEVD ----------------
    st.subheader("Forecast Error Variance Decomposition (FEVD)")

    fevd = var_results.fevd(irf_horizon)
    decomp = fevd.decomp * 100          # [variable, horizon, shock] in percent
    periods = list(range(1, decomp.shape[1] + 1))

    def rgba(hex_colour, alpha):
        h = hex_colour.lstrip("#")
        return f"rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{alpha})"

    fig = make_subplots(
        rows=k, cols=1, shared_xaxes=True, vertical_spacing=0.12 / max(k, 1),
        subplot_titles=[f"Forecast error variance of {n}" for n in names],
    )
    for i in range(k):
        for j in range(k):
            colour = PALETTE[j % len(PALETTE)]
            # Stacked bars: each segment is one shock's share; segments add up to 100%
            fig.add_bar(
                x=periods, y=decomp[i, :, j], name=f"Shock: {names[j]}",
                marker=dict(color=rgba(colour, 0.85), line=dict(color=rgba(colour, 1), width=1)),
                legendgroup=names[j], showlegend=(i == 0),
                hovertemplate=(f"Variable: {names[i]}<br>Shock: {names[j]}<br>Period %{{x}}"
                               "<br>Share: %{y:.2f}%<extra></extra>"),
                row=i + 1, col=1,
            )
        fig.update_yaxes(range=[0, 100], ticksuffix="%", row=i + 1, col=1)
    fig.update_annotations(font_size=FONT_SIZE)
    fig.update_xaxes(title_text="Forecast horizon (periods)", dtick=1, row=k)
    fig.update_layout(barmode="stack", bargap=0.25, height=max(380, 240 * k), hovermode="x unified",
                       margin=dict(l=14, r=14, t=44, b=14),
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", x=1, xanchor="right"))
    fig.update_xaxes(gridcolor=GRID)
    fig.update_yaxes(gridcolor=GRID)
    show_chart(fig, key="var_fevd")
    st.caption("Each panel splits one company's forecast error variance into the share caused by each "
               "company's shock, for every forecast horizon. Shocks are orthogonalised (Cholesky) in the "
               "order the companies were selected, so changing the order can change the shares.")

    # Summary at the final horizon
    last = decomp[:, -1, :]
    summary = pd.DataFrame(last, index=names, columns=[f"Shock: {n}" for n in names]).round(2)
    summary.insert(0, "Own shock (%)", [round(last[i, i], 2) for i in range(k)])
    summary.insert(1, "Other shocks (%)", [round(100 - last[i, i], 2) for i in range(k)])
    summary.index.name = f"Variable (period {periods[-1]})"
    st.dataframe(summary, width="stretch")

    bullets = []
    for i, n in enumerate(names):
        others = [(names[j], last[i, j]) for j in range(k) if j != i]
        top_name, top_share = max(others, key=lambda x: x[1])
        bullets.append(
            f"- **{n}:** {last[i, i]:.1f}% of its forecast uncertainty is explained by its own shocks and "
            f"{100 - last[i, i]:.1f}% by shocks to the other companies, mostly **{top_name}** ({top_share:.1f}%)."
        )
    st.markdown(
        "**Interpretation:**  \n"
        f"FEVD shows what percentage of a variable's forecast uncertainty is explained by its own shock and "
        f"by the shocks to the other variables. At a horizon of {periods[-1]} periods:\n"
        + "\n".join(bullets)
        + "\n\nA high own-shock share means the company's returns are driven mainly by its own news; a high "
          "share from other companies means it is strongly influenced by them."
    )

# ==================================================
# ======================= VECM =====================
# ==================================================
if model_type == "VECM":

    st.subheader("Vector Error Correction Model (VECM)")

    # ---------------- Johansen Test ----------------
    johansen_res = johansen_test(
        returns,
        det_order=0,
        k_ar_diff=max_lags
    )

    trace_stats = johansen_res.lr1
    crit_90 = johansen_res.cvt[:, 0]
    crit_95 = johansen_res.cvt[:, 1]
    crit_99 = johansen_res.cvt[:, 2]

    johansen_df = pd.DataFrame({
        "Hypothesis (r ≤)": range(len(trace_stats)),
        "Trace Statistic": trace_stats.round(2),
        "90% Critical Value": crit_90.round(2),
        "95% Critical Value": crit_95.round(2),
        "99% Critical Value": crit_99.round(2)
    })

    st.markdown("### 🔍 Johansen Cointegration Test")
    st.dataframe(johansen_df, width="stretch")

    coint_rank = sum(trace_stats > crit_95)

    st.success(
        f"Estimated Number of Cointegrating Relations (5% level): **{coint_rank}**"
    )

    if coint_rank == 0:
        st.warning(
            "No cointegration detected at the 5% level. "
            "VECM may not be appropriate."
        )
        st.stop()

    # ---------------- VECM Fit ----------------
    vecm_results = fit_vecm(
        returns,
        coint_rank=coint_rank,
        k_ar_diff=max_lags
    )

    # ---------------- Long-Run ----------------
    st.subheader("🔗 Long-Run Equilibrium (Cointegrating Vectors)")

    beta = pd.DataFrame(
        vecm_results.beta,
        index=returns.columns,
        columns=[f"Cointegrating Vector {i+1}" for i in range(coint_rank)]
    )

    st.dataframe(beta.round(4), width="stretch")

    st.markdown("""
    **Long-run interpretation:**  
    Cointegrating vectors define the equilibrium relationship
    binding the selected organisations over time.
    """)

    # ---------------- Short-Run ----------------
    st.subheader("⚖️ Short-Run Adjustment (Error Correction Terms)")

    alpha = pd.DataFrame(
        vecm_results.alpha,
        index=returns.columns,
        columns=[f"ECM {i+1}" for i in range(coint_rank)]
    )

    st.dataframe(alpha.round(4), width="stretch")

    st.markdown("""
    **Short-run interpretation:**  
    - Significant negative coefficients indicate adjustment toward equilibrium  
    - Organisations with weak coefficients act as long-run leaders  
    - Others absorb short-run shocks
    """)

    # ---------------- Summary ----------------
    with st.expander("📄 Full VECM Model Summary"):
        st.text(vecm_results.summary())
