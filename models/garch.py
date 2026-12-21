"""
ARCH / GARCH volatility modelling, following "ArchGarch App.docx":
ARCH-LM test -> ARCH(1..n) -> recommendation -> GARCH(1,1) -> comparison.

Returns are modelled in percent (returns * 100), as in the original app.
"""
import numpy as np
import pandas as pd
from arch import arch_model
from scipy.stats import chi2, norm
from statsmodels.stats.diagnostic import acorr_ljungbox, het_arch

LM_LAGS = 5          # lags for ARCH-LM tests
LB_LAGS = 10         # lags for Ljung-Box tests
TEST_SHARE = 0.2     # last 20% of observations used for out-of-sample forecasts


def fit_garch(returns, p=1, q=1):
    """
    Fit GARCH(p,q) model
    Returns fitted model
    """
    model = arch_model(
        returns * 100,
        mean="Constant",
        vol="Garch",
        p=p,
        q=q,
        dist="normal"
    )

    results = model.fit(disp="off")
    return results


# --------------------------------------------------
# ARCH-LM heteroskedasticity test on raw returns
# --------------------------------------------------
def arch_lm_test(returns, nlags=LM_LAGS):
    r = (returns * 100).dropna()
    lm, lm_p, f_stat, f_p = het_arch(r - r.mean(), nlags=nlags)
    return {"F-Statistic": f_stat, "P-Value": f_p, "LM Statistic": lm, "LM P-Value": lm_p}


# --------------------------------------------------
# Single model estimation + diagnostics + risk
# --------------------------------------------------
def _build(y, p, q):
    if q == 0:
        return arch_model(y, mean="Constant", vol="ARCH", p=p, dist="normal")
    return arch_model(y, mean="Constant", vol="GARCH", p=p, q=q, dist="normal")


def evaluate_model(returns, p, q=0, sig=0.05):
    """
    Estimate ARCH(p) (q=0) or GARCH(p,q) and compute everything the page shows.
    """
    y = (returns * 100).dropna()
    name = f"ARCH({p})" if q == 0 else f"GARCH({p},{q})"
    res = _build(y, p, q).fit(disp="off")

    params, pvals = res.params, res.pvalues
    alphas = [f"alpha[{i}]" for i in range(1, p + 1)]
    betas = [f"beta[{i}]" for i in range(1, q + 1)]

    # Joint significance of the ARCH terms (Wald test: all alphas = 0)
    a = params[alphas].values
    cov = res.param_cov.loc[alphas, alphas].values
    try:
        wald = float(a @ np.linalg.solve(cov, a))
        joint_p = float(chi2.sf(wald, len(alphas)))
    except np.linalg.LinAlgError:
        joint_p = np.nan

    # Residual diagnostics on standardised residuals
    z = res.std_resid.dropna()
    lm_p = het_arch(z, nlags=LM_LAGS)[1]
    lb_p = float(acorr_ljungbox(z, lags=[LB_LAGS])["lb_pvalue"].iloc[0])
    lb2_p = float(acorr_ljungbox(z ** 2, lags=[LB_LAGS])["lb_pvalue"].iloc[0])

    # Risk
    persistence = float(params[alphas].sum() + (params[betas].sum() if betas else 0))
    omega = float(params["omega"])
    long_run_var = omega / (1 - persistence) if persistence < 1 else np.nan
    half_life = np.log(0.5) / np.log(persistence) if 0 < persistence < 1 else np.nan

    next_var = float(res.forecast(horizon=1, reindex=False).variance.iloc[-1, 0])
    mu = float(params["mu"])
    var95 = -(mu + norm.ppf(0.05) * np.sqrt(next_var))
    var99 = -(mu + norm.ppf(0.01) * np.sqrt(next_var))

    # Out-of-sample: estimate on the first 80%, forecast 1 step ahead over the last 20%
    split = int(len(y) * (1 - TEST_SHARE))
    oos = _build(y, p, q).fit(last_obs=y.index[split], disp="off")
    fc = oos.forecast(horizon=1, start=y.index[split - 1], reindex=False).variance.iloc[:, 0]
    realised = y.shift(-1).reindex(fc.index)
    valid = realised.notna()
    fc, realised = fc[valid], realised[valid]
    err = realised ** 2 - fc
    mspe = float((err ** 2).mean())           # mean squared prediction error
    rmse = float(np.sqrt(mspe))
    mae = float(err.abs().mean())
    mu_oos = float(oos.params["mu"])
    var95_line = mu_oos + norm.ppf(0.05) * np.sqrt(fc)
    var99_line = mu_oos + norm.ppf(0.01) * np.sqrt(fc)
    breaches_95 = int((realised < var95_line).sum())
    breaches_99 = int((realised < var99_line).sum())
    # Dates are shifted to the day each forecast applies to (forecast made at t is for t+1)
    next_days = y.index[y.index.get_indexer(fc.index) + 1]
    backtest = pd.DataFrame({"Return": realised.values, "Forecast Variance": fc.values,
                             "VaR 95%": var95_line.values, "VaR 99%": var99_line.values}, index=next_days)

    param_table = pd.DataFrame({
        "Parameter": [_label(k) for k in params.index],
        "Estimate": params.values,
        "Std. Error": res.std_err.values,
        "P-Value": pvals.values,
        "Significant": np.where(pvals.values < sig, "Yes", "No"),
    })

    return {
        "name": name, "p": p, "q": q,
        "params": param_table,
        "aic": float(res.aic), "bic": float(res.bic), "loglik": float(res.loglikelihood),
        "converged": res.convergence_flag == 0,
        "n_sig_arch": int((pvals[alphas] < sig).sum()),
        "highest_sig": bool(pvals[alphas[-1]] < sig),
        "joint_p": joint_p,
        "lm_p": float(lm_p), "lb_p": lb_p, "lb2_p": lb2_p,
        "resid_ok": bool(lm_p >= sig and lb2_p >= sig),
        "persistence": persistence, "long_run_var": long_run_var, "half_life": half_life,
        "stationary": persistence < 1,
        "var95": var95, "var99": var99,
        "mspe": mspe, "rmse": rmse, "mae": mae,
        "breaches_95": breaches_95, "breaches_99": breaches_99, "test_days": int(len(realised)),
        "cond_vol": res.conditional_volatility,
        "backtest": backtest,
        "returns_pct": y,
    }


def _label(name):
    return {"mu": "μ", "omega": "ω"}.get(name, name.replace("alpha[", "α").replace("beta[", "β").replace("]", ""))


# --------------------------------------------------
# Recommendation
# --------------------------------------------------
def recommend_arch(models):
    """
    Pick the ARCH order using significance, information criteria, residual
    diagnostics and parsimony (in that order of filtering).
    """
    pool = [m for m in models if m["highest_sig"] and (np.isnan(m["joint_p"]) or m["joint_p"] < 0.05)] or models
    passing = [m for m in pool if m["resid_ok"]]
    candidates = passing or pool
    best = min(candidates, key=lambda m: (m["bic"], m["p"]))

    reasons = []
    lowest_aic = min(models, key=lambda m: m["aic"])
    lowest_bic = min(models, key=lambda m: m["bic"])
    if best is lowest_bic and best is lowest_aic:
        reasons.append(f"{best['name']} has the lowest AIC ({best['aic']:,.1f}) and BIC ({best['bic']:,.1f}).")
    elif best is lowest_bic:
        reasons.append(f"{best['name']} has the lowest BIC ({best['bic']:,.1f}); "
                       f"{lowest_aic['name']} has a slightly lower AIC but uses more parameters.")
    else:
        reasons.append(f"{best['name']} has the lowest BIC ({best['bic']:,.1f}) among the models whose "
                       "highest-order ARCH term is significant.")

    if best["highest_sig"]:
        reasons.append(f"Its highest-order ARCH term is significant (ARCH terms jointly significant, "
                       f"p = {best['joint_p']:.4f}).")
    higher = [m for m in models if m["p"] > best["p"]]
    if higher:
        insignificant = [m["name"] for m in higher if not m["highest_sig"]]
        reasons.append("Higher-order specifications do not improve the fit enough to justify extra parameters"
                       + (f" ({', '.join(insignificant)} {'adds' if len(insignificant) == 1 else 'add'} "
                          "insignificant terms)." if insignificant else "."))
    if best["resid_ok"]:
        reasons.append("Residual diagnostics pass: no remaining ARCH effects or autocorrelation in squared "
                       "standardised residuals.")
    else:
        reasons.append("Residual diagnostics still show some volatility clustering, which suggests a GARCH term "
                       "(lagged variance) is needed.")
    return best, reasons


def best_models(models):
    """Best model by information criteria and by forecast accuracy (MSPE), kept separate."""
    by_ic = min(models, key=lambda m: m["bic"])
    by_fc = min(models, key=lambda m: m["mspe"])
    return by_ic, by_fc
