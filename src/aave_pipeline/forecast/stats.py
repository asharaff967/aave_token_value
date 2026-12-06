"""Test statistics for the regressions and forecast comparisons (paper outline Sections 5.2-5.3)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats

NW_LAGS = 4  # Newey-West lags for weekly data (about one month)


def nw_ols(y: pd.Series, X: pd.DataFrame, lags: int = NW_LAGS):
    """OLS with a constant and Newey-West (HAC) standard errors."""
    d = pd.concat([y, X], axis=1).dropna()
    return sm.OLS(d.iloc[:, 0], sm.add_constant(d.iloc[:, 1:])).fit(cov_type="HAC", cov_kwds={"maxlags": lags})


def r2_oos(y, f, bench) -> float:
    """Campbell-Thompson out-of-sample R²: 1 - SSE(model) / SSE(benchmark)."""
    y, f, bench = map(np.asarray, (y, f, bench))
    return 1 - np.sum((y - f) ** 2) / np.sum((y - bench) ** 2)


def _hac_mean_t(d: np.ndarray, lags: int) -> float:
    """t-statistic for mean(d) = 0 with a Bartlett-kernel long-run variance."""
    d = np.asarray(d, float)
    n, m = len(d), d.mean()
    u = d - m
    lrv = u @ u / n
    for k in range(1, lags + 1):
        lrv += 2 * (1 - k / (lags + 1)) * (u[k:] @ u[:-k]) / n
    return m / np.sqrt(lrv / n) if lrv > 0 else np.nan


def diebold_mariano(e_a, e_b, h: int = 1) -> dict:
    """DM test of equal squared-error loss, with the Harvey-Leybourne-Newbold small-sample correction.

    d_t = e_a² - e_b². A positive statistic means model b has smaller errors.
    p_one_sided tests H1: model b is more accurate. Valid for non-nested models;
    for nested models use clark_west.
    """
    e_a, e_b = np.asarray(e_a, float), np.asarray(e_b, float)
    d = e_a ** 2 - e_b ** 2
    n = len(d)
    t = _hac_mean_t(d, max(h - 1, 0))
    t *= np.sqrt((n + 1 - 2 * h + h * (h - 1) / n) / n)
    return {"stat": t, "p_one_sided": 1 - stats.t.cdf(t, n - 1), "p_two_sided": 2 * (1 - stats.t.cdf(abs(t), n - 1)),
            "mean_loss_diff": d.mean(), "n": n}


def clark_west(y, f_small, f_big, lags: int = 0) -> dict:
    """Clark-West (2007) test that a larger model, which nests the smaller one, forecasts better.

    Adjusts the MSE difference for the noise the larger model adds by estimating
    parameters that are zero under the null. One-sided; reject for large values.
    """
    y, fs, fb = (np.asarray(a, float) for a in (y, f_small, f_big))
    adj = (y - fs) ** 2 - ((y - fb) ** 2 - (fs - fb) ** 2)
    t = _hac_mean_t(adj, lags)
    return {"stat": t, "p_one_sided": 1 - stats.norm.cdf(t), "n": len(adj)}


def pesaran_timmermann(y, f) -> dict:
    """Pesaran-Timmermann (1992) test that forecast signs predict actual signs. One-sided."""
    y, f = np.asarray(y) > 0, np.asarray(f) > 0
    n = len(y)
    p_hat = np.mean(y == f)
    py, pf = y.mean(), f.mean()
    p_star = py * pf + (1 - py) * (1 - pf)
    v_hat = p_star * (1 - p_star) / n
    v_star = ((2 * py - 1) ** 2 * pf * (1 - pf) / n + (2 * pf - 1) ** 2 * py * (1 - py) / n
              + 4 * py * pf * (1 - py) * (1 - pf) / n ** 2)
    denom = v_hat - v_star
    s = (p_hat - p_star) / np.sqrt(denom) if denom > 0 else np.nan
    return {"hit_rate": p_hat, "stat": s, "p_one_sided": 1 - stats.norm.cdf(s) if denom > 0 else np.nan}


def vif(X: pd.DataFrame) -> pd.Series:
    """Variance inflation factor of each column (with a constant)."""
    X = X.dropna()
    out = {}
    for c in X.columns:
        others = X.drop(columns=c)
        r2 = sm.OLS(X[c], sm.add_constant(others)).fit().rsquared if len(others.columns) else 0.0
        out[c] = 1 / (1 - r2) if r2 < 1 else np.inf
    return pd.Series(out)
