"""H2/H3 historical regressions and the H4 walk-forward forecasts (paper outline Sections 5.2-5.3).

Walk-forward design
  * Expanding window. The first training window ends 31 Dec 2023; each later
    quarter is one test fold (forecast origins in that quarter).
  * A training row dated t has its target realized at t + 1 week, so a fold
    whose first origin is S trains only on rows dated before S.
  * Scaling and the Ridge/Lasso penalty are chosen inside each training window
    (time-series cross-validation), never on test weeks.
  * Every model is scored on the same test weeks.
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LassoCV, LinearRegression, RidgeCV
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from . import stats
from .weekly import FUNDAMENTALS, MARKET

FIRST_TEST_QUARTER = "2024Q1"
ESTIMATORS = ["ols", "ridge", "lasso"]
H3_BLOCK = ["loan_g", "d_util", "d_borrow_apr", "rev_surprise", "gho_flow", "steth_spread"]

# Forecast models: name -> feature list. M0 has no features.
MODELS = {
    "M1": MARKET,
    "M2": MARKET + FUNDAMENTALS,
    # H2 out of sample: the market model plus one size measure
    "L": MARKET + ["loan_g"],
    "T": MARKET + ["tvl_tok_g"],
    "T_usd": MARKET + ["tvl_usd_g"],
}


def make_estimator(kind: str, n_train: int):
    cv = TimeSeriesSplit(n_splits=5 if n_train >= 60 else 3)
    if kind == "ols":
        reg = LinearRegression()
    elif kind == "ridge":
        reg = RidgeCV(alphas=np.logspace(-2, 4, 40), cv=cv)
    elif kind == "lasso":
        reg = LassoCV(alphas=50, cv=cv, max_iter=50_000)
    else:
        raise ValueError(kind)
    return make_pipeline(StandardScaler(), reg)


def with_horizon(w: pd.DataFrame, h: int) -> pd.DataFrame:
    """Replace the target with the AAVE log return over the next h weeks (t -> t+h)."""
    if h == 1:
        return w
    w = w.copy()
    w["target"] = sum(w["r_aave"].shift(-k) for k in range(1, h + 1))
    return w


def folds(w: pd.DataFrame, first_test_quarter: str = FIRST_TEST_QUARTER, h: int = 1, window: int | None = None):
    """Yield (quarter, train index, test index).

    A row dated t has its h-week target realized at t + h weeks, so training rows
    must be dated at or before origin - h weeks. window: keep only the latest
    `window` training rows (rolling instead of expanding).
    """
    usable = w[w["target"].notna()]
    for q in sorted(usable.loc[usable["quarter"] >= first_test_quarter, "quarter"].unique()):
        test = usable.index[usable["quarter"] == q]
        origin = usable.loc[test, "date"].min()
        train = usable.index[usable["date"] <= origin - pd.Timedelta(weeks=h)]
        if window:
            train = train[-window:]
        yield q, train, test


def walk_forward(w: pd.DataFrame, models: dict = MODELS, estimators=ESTIMATORS,
                 first_test_quarter: str = FIRST_TEST_QUARTER, winsorize: float | None = None,
                 h: int = 1, window: int | None = None):
    """Return (predictions, lasso selections).

    predictions: one row per test week with the realized target and one column per model.
    winsorize: if set (for example 0.01), clip every feature at that quantile of the training window.
    h: forecast horizon in weeks. window: rolling training window in weeks (None = expanding).
    """
    w = with_horizon(w, h)
    cols = sorted({c for f in models.values() for c in f})
    w = w.dropna(subset=cols).reset_index(drop=True)
    preds, picks = [], []
    for q, tr, te in folds(w, first_test_quarter, h, window):
        y = w.loc[tr, "target"]
        out = w.loc[te, ["date", "quarter", "target"]].copy()
        out["M0_zero"] = 0.0
        out["M0_mean"] = y.mean()
        for name, feats in models.items():
            Xtr, Xte = w.loc[tr, feats], w.loc[te, feats]
            if winsorize:
                lo, hi = Xtr.quantile(winsorize), Xtr.quantile(1 - winsorize)
                Xtr, Xte = Xtr.clip(lo, hi, axis=1), Xte.clip(lo, hi, axis=1)
            for kind in estimators if name in ("M1", "M2") else ["ols"]:
                est = make_estimator(kind, len(tr))
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", ConvergenceWarning)
                    est.fit(Xtr, y)
                out[f"{name}_{kind}"] = est.predict(Xte)
                if name == "M2" and kind == "lasso":
                    coef = pd.Series(est[-1].coef_, index=feats)
                    picks.append({"quarter": q, "n_train": len(tr), **(coef != 0).astype(int).to_dict()})
        preds.append(out)
    return pd.concat(preds, ignore_index=True), pd.DataFrame(picks)


def score(p: pd.DataFrame, model: str, bench: str = "M0_mean") -> dict:
    y, f = p["target"], p[model]
    pt = stats.pesaran_timmermann(y, f)
    return {"model": model, "R2_oos": stats.r2_oos(y, f, p[bench]), "R2_oos_vs_zero": stats.r2_oos(y, f, p["M0_zero"]),
            "RMSE": np.sqrt(np.mean((y - f) ** 2)), "MAE": np.mean(np.abs(y - f)),
            "hit_rate": pt["hit_rate"], "PT_p": pt["p_one_sided"], "n": len(p)}


def score_table(p: pd.DataFrame) -> pd.DataFrame:
    models = [c for c in p.columns if c not in ("date", "quarter", "target")]
    return pd.DataFrame([score(p, m) for m in models]).set_index("model")


def _pair(y, fa, fb, nested: bool, h: int) -> dict:
    if np.allclose(fa, fb):
        return {"DM": np.nan, "DM_p": np.nan, "CW": np.nan, "CW_p": np.nan, "note": "identical forecasts"}
    dm = stats.diebold_mariano(y - fa, y - fb, h)
    cw = stats.clark_west(y, fa, fb, lags=h - 1) if nested else {"stat": np.nan, "p_one_sided": np.nan}
    return {"DM": dm["stat"], "DM_p": dm["p_one_sided"], "CW": cw["stat"], "CW_p": cw["p_one_sided"], "note": ""}


def comparisons(p: pd.DataFrame, h: int = 1) -> pd.DataFrame:
    """Table 5: M2 vs. M1 for each estimator (nested: Clark-West, plus DM as planned) and loans vs. TVL (DM)."""
    rows = []
    y = p["target"]
    pairs = [(f"M1_{k}", f"M2_{k}", True, f"M2 vs. M1 ({k})") for k in ESTIMATORS if f"M2_{k}" in p]
    pairs += [("T_ols", "L_ols", False, "L vs. T (H2)"), ("T_usd_ols", "L_ols", False, "L vs. T$ (H2)"),
              ("M1_ols", "L_ols", True, "L vs. M1"), ("M1_ols", "T_ols", True, "T vs. M1")]
    for a, b, nested, label in pairs:
        if a in p and b in p:
            rows.append({"comparison": label, "better_if_positive": b, **_pair(y, p[a], p[b], nested, h), "n": len(p)})
    return pd.DataFrame(rows).set_index("comparison")


def regimes(p: pd.DataFrame, w: pd.DataFrame, models=("M1_ols", "M2_ols", "M2_ridge", "M2_lasso")) -> pd.DataFrame:
    """R²_oos by regime. Bull/bear uses ETH's trailing 13-week return at the forecast origin (known then)."""
    eth = w.set_index("date")["r_eth"].rolling(13).sum()
    d = p.copy()
    d["market"] = np.where(eth.reindex(d["date"]).to_numpy() >= 0, "ETH up (13 wk)", "ETH down (13 wk)")
    d["buybacks"] = np.where(w.set_index("date")["buyback"].reindex(d["date"]).to_numpy() == 1, "buybacks on", "buybacks off")
    rows = []
    for col in ["market", "buybacks"]:
        for g, s in d.groupby(col):
            row = {"regime": g, "weeks": len(s)}
            for m in models:
                row[m] = stats.r2_oos(s["target"], s[m], s["M0_mean"])
            rows.append(row)
    return pd.DataFrame(rows).set_index("regime")


# ---- H2 / H3: contemporaneous regressions on the full sample -----------------

def historical(w: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Table 3. r_AAVE,t on ETH and BTC plus one size measure (H2), and plus a fundamentals block (H3).

    Returns a coefficient table (standardized size coefficient, HAC t-stat) and the H3 joint test.
    """
    d = w.dropna(subset=["r_aave", "r_eth", "r_btc", "loan_g", "tvl_tok_g", "tvl_usd_g", *H3_BLOCK]).copy()
    base = ["r_eth", "r_btc"]
    specs = {"Baseline": [], "L (loans, tokens)": ["loan_g"], "T (TVL, tokens)": ["tvl_tok_g"],
             "T$ (TVL, dollars)": ["tvl_usd_g"], "L + T": ["loan_g", "tvl_tok_g"], "H3 block": H3_BLOCK}
    base_r2 = stats.nw_ols(d["r_aave"], d[base]).rsquared_adj
    rows = []
    for name, extra in specs.items():
        res = stats.nw_ols(d["r_aave"], d[base + extra])
        row = {"model": name, "n": int(res.nobs), "adj_R2": res.rsquared_adj, "d_adj_R2": res.rsquared_adj - base_r2,
               "beta_eth": res.params["r_eth"], "t_eth": res.tvalues["r_eth"],
               "beta_btc": res.params["r_btc"], "t_btc": res.tvalues["r_btc"]}
        for v in ["loan_g", "tvl_tok_g", "tvl_usd_g"]:
            if v in extra:
                row[f"gamma_{v}"] = res.params[v]
                row[f"gamma_{v}_per_sd"] = res.params[v] * d[v].std()
                row[f"t_{v}"] = res.tvalues[v]
        rows.append(row)
    full = stats.nw_ols(d["r_aave"], d[base + H3_BLOCK])
    wald = full.wald_test(" = 0, ".join(H3_BLOCK) + " = 0", scalar=True)
    h3 = {"chi2": float(wald.statistic), "p": float(wald.pvalue), "df": len(H3_BLOCK),
          "coefs": pd.DataFrame({"coef": full.params[H3_BLOCK], "per_sd": full.params[H3_BLOCK] * d[H3_BLOCK].std(),
                                 "t": full.tvalues[H3_BLOCK], "p": full.pvalues[H3_BLOCK]})}
    return pd.DataFrame(rows).set_index("model"), h3


def next_week(w: pd.DataFrame) -> pd.DataFrame:
    """Fit on every week with a realized target and forecast the week after the last cutoff (slide 13's implied price)."""
    cols = MARKET + FUNDAMENTALS
    train = w.dropna(subset=cols + ["target"])
    last = w.dropna(subset=cols).iloc[[-1]]
    rows = []
    for name, kind in [("M0_mean", None), ("M1_ols", "ols"), ("M2_ridge", "ridge"), ("M2_lasso", "lasso")]:
        if kind is None:
            r = train["target"].mean()
        else:
            feats = MODELS[name[:2]]
            r = make_estimator(kind, len(train)).fit(train[feats], train["target"]).predict(last[feats])[0]
        rows.append({"model": name, "origin": last["date"].iloc[0], "forecast_log_return": r})
    return pd.DataFrame(rows)




ROBUSTNESS = {
    "Main: 1-week horizon, expanding window": {},
    "4-week horizon": {"h": 4},
    "Rolling 52-week window": {"window": 52},
    "Features winsorized at 1% / 99% (training quantiles)": {"winsorize": 0.01},
    "Drop the rsETH crash weeks (Apr 2026) from training and testing": {"drop": ("2026-04-12", "2026-05-03")},
}


def robustness(w: pd.DataFrame) -> pd.DataFrame:
    """Table 7: one choice changed at a time; R²_oos (vs. the historical mean) and the M2 vs. M1 tests."""
    rows = []
    for name, opt in ROBUSTNESS.items():
        opt = dict(opt)
        d = w
        if "drop" in opt:
            lo, hi = map(pd.Timestamp, opt.pop("drop"))
            d = w[(w["date"] < lo) | (w["date"] > hi)].reset_index(drop=True)
        h = opt.get("h", 1)
        p, _ = walk_forward(d, {"M1": MODELS["M1"], "M2": MODELS["M2"]}, ["ols", "ridge"], **opt)
        c = comparisons(p, h)
        rows.append({"check": name, "weeks": len(p),
                     "R2_M1_ols": stats.r2_oos(p["target"], p["M1_ols"], p["M0_mean"]),
                     "R2_M2_ols": stats.r2_oos(p["target"], p["M2_ols"], p["M0_mean"]),
                     "R2_M2_ridge": stats.r2_oos(p["target"], p["M2_ridge"], p["M0_mean"]),
                     "CW_p_ridge": c.loc["M2 vs. M1 (ridge)", "CW_p"]})
    return pd.DataFrame(rows).set_index("check")


def daily_revenue_check(chains: pd.DataFrame, prices: pd.DataFrame, start=None, horizons=(1, 3)) -> pd.DataFrame:
    """Robustness, daily: does a revenue surprise on day D predict AAVE's return over the next 1 or 3 days?

    Surprise_D = (revenue_D - revenue_{D-1}) / (AAVE price at D x 16M). Revenue for day D is known at
    D+1 00:00, so the return window starts there: ln(P_{D+1+k} / P_{D+1}). ETH and BTC returns over the
    same window are controls, so the coefficient reads as AAVE's own (abnormal) response. HAC SEs.
    """
    from .weekly import AAVE_SUPPLY, START
    start = START if start is None else start
    rev = chains.groupby("date")["revenue_usd"].sum(min_count=1)
    px = prices.set_index("date")[["aave_usd", "btc_usd", "eth_usd"]]
    lp = np.log(px)
    d = pd.DataFrame({"surprise": rev.diff() / (px["aave_usd"] * AAVE_SUPPLY)})
    rows = []
    for k in horizons:
        fwd = lp.shift(-(1 + k)) - lp.shift(-1)
        x = d.join(fwd.rename(columns=lambda c: "f_" + c.split("_")[0]))
        x = x[x.index >= start].dropna()
        x["surprise_sd"] = x["surprise"] / x["surprise"].std()
        res = stats.nw_ols(x["f_aave"], x[["surprise_sd", "f_eth", "f_btc"]], lags=max(k, 5))
        rows.append({"horizon_days": k, "n_days": int(res.nobs), "coef_per_sd": res.params["surprise_sd"],
                     "t": res.tvalues["surprise_sd"], "p": res.pvalues["surprise_sd"]})
    return pd.DataFrame(rows).set_index("horizon_days")
