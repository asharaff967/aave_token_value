"""Extensions the professor asked for after the presentation (7 Dec 2026).

1. USDC borrow-rate level buckets (cost of leverage / "animal spirits"), in place of the change in the rate.
2. A v3/V4 regime dummy.
3. Momentum look-back sensitivity: 2, 4, 8 and 12 weeks instead of the fixed 4.

Run: python -m aave_pipeline.forecast.extensions   (needs the weekly panel; `make models` first)
Writes data/processed/extensions_*.csv and reports/extensions.md.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..config import PROCESSED
from . import models, stats
from .report import md_table
from .weekly import FUNDAMENTALS, MARKET, sundays, weekly_flow_mean

REPORTS = PROCESSED.parent.parent / "reports"
V4_LIVE = pd.Timestamp("2026-03-30")      # first V4 data on DefiLlama (reports/coverage.md)
# Cumulative level dummies, base = rate at or below 4%. The professor suggested 2/3/4%, but the weekly rate never fell
# below 2.2% and was above 4% in 161 of 197 weeks, so those cutoffs would leave almost no low-rate weeks.
BUCKETS = [(0.04, "usdc_gt4"), (0.06, "usdc_gt6"), (0.08, "usdc_gt8")]


def usdc_borrow_daily(panel: pd.DataFrame) -> pd.Series:
    """Variable borrow APR of USDC on Ethereum Core v3 (live from 28 Jan 2023, before the weekly sample starts)."""
    u = panel[(panel["chain"] == "Ethereum") & (panel["market"] == "Core") & (panel["asset"] == "USDC") & (panel["version"] == "v3")]
    return u.set_index("date")["borrow_apr"].sort_index()


def add_columns(w: pd.DataFrame, panel: pd.DataFrame, prices: pd.DataFrame) -> pd.DataFrame:
    w = w.copy()
    cut = sundays(w["date"].max())
    usdc = weekly_flow_mean(usdc_borrow_daily(panel), cut)        # mean over S_{t-1} .. S_t - 1: known at S_t
    w["usdc_borrow"] = w["date"].map(usdc)
    w["d_usdc_borrow"] = w["date"].map(usdc.diff())
    for lo, name in BUCKETS:
        w[name] = (w["usdc_borrow"] > lo).astype(float)
    w["v4"] = (w["date"] > V4_LIVE).astype(float)
    w["loan_x_buyback"] = w["loan_g"] * w["buyback"]
    w["loan_x_usdc_gt8"] = w["loan_g"] * w["usdc_gt8"]
    w["loan_x_v4"] = w["loan_g"] * w["v4"]
    # Look-backs come from the full daily price history, so the 8- and 12-week windows are defined from the first
    # sample week. (Shifting the weekly cutoff grid, which starts only 5 weeks before the sample, left them missing
    # for the first 3 and 7 weeks and silently shortened those models' training windows.)
    lp = np.log(prices.set_index("date")["aave_usd"])
    for k in (2, 4, 8, 12):
        w[f"mom{k}_aave"] = w["date"].map(lp - lp.shift(7 * k, freq="D").reindex(lp.index))
    return w


def ols_table(w: pd.DataFrame, y: str, specs: dict) -> pd.DataFrame:
    """One column per spec: coefficient, Newey-West SE, t; plus N and adjusted R²."""
    out = {}
    for name, xs in specs.items():
        f = stats.nw_ols(w[y], w[xs])
        col = {}
        for v in ["const"] + xs:
            col[(v, "coef")], col[(v, "se")], col[(v, "t")] = f.params[v], f.bse[v], f.tvalues[v]
        col[("N", "")], col[("adj_R2", "")] = int(f.nobs), f.rsquared_adj
        out[name] = pd.Series(col)
    return pd.DataFrame(out)


def oos(w: pd.DataFrame, feats: dict) -> pd.DataFrame:
    """Walk-forward next-week scores (OLS) and Clark-West p against the market-only model M1."""
    p, _ = models.walk_forward(w, {"M1": MARKET, **feats}, ["ols"])
    rows = [{"model": "M1", "R2_oos": stats.r2_oos(p["target"], p["M1_ols"], p["M0_mean"]), "CW_p_vs_M1": np.nan}]
    for name in feats:
        cw = stats.clark_west(p["target"], p["M1_ols"], p[f"{name}_ols"])
        rows.append({"model": name, "R2_oos": stats.r2_oos(p["target"], p[f"{name}_ols"], p["M0_mean"]), "CW_p_vs_M1": cw["p_one_sided"]})
    return pd.DataFrame(rows).set_index("model").assign(n=len(p))


def momentum(w: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for k in (2, 4, 8, 12):
        mk = [c if c != "mom4_aave" else f"mom{k}_aave" for c in MARKET]
        p, _ = models.walk_forward(w, {"M1": mk, "M2": mk + FUNDAMENTALS}, ["ols", "ridge"])
        f = stats.nw_ols(w["target"], w[mk])
        cw = stats.clark_west(p["target"], p["M1_ridge"], p["M2_ridge"])
        rows.append({"lookback_weeks": k, "mom_coef_full_sample": f.params[f"mom{k}_aave"], "mom_t": f.tvalues[f"mom{k}_aave"],
                     "R2_oos_M1_ols": stats.r2_oos(p["target"], p["M1_ols"], p["M0_mean"]),
                     "R2_oos_M2_ols": stats.r2_oos(p["target"], p["M2_ols"], p["M0_mean"]),
                     "R2_oos_M2_ridge": stats.r2_oos(p["target"], p["M2_ridge"], p["M0_mean"]),
                     "CW_p_M2_vs_M1_ridge": cw["p_one_sided"], "n": len(p)})
    return pd.DataFrame(rows).set_index("lookback_weeks")


def main():
    w = pd.read_parquet(PROCESSED / "weekly_panel.parquet")
    panel = pd.read_parquet(PROCESSED / "pool_panel.parquet", columns=["date", "chain", "version", "market", "asset", "borrow_apr"])
    prices = pd.read_parquet(PROCESSED / "daily_prices.parquet")
    w = add_columns(w, panel, prices)

    base = ["r_eth", "r_btc", "loan_g"]
    check = ols_table(w, "r_aave", {"Table 9 (3), rebuilt": base + ["buyback", "loan_x_buyback", "d_usdc_borrow"]})
    usdc = ols_table(w, "r_aave", {
        "(U1) buckets": base + [n for _, n in BUCKETS],
        "(U2) + loans x >8%": base + [n for _, n in BUCKETS] + ["loan_x_usdc_gt8"]})
    # U3 / V3 predict next week: the target (next week's AAVE return) on week-t variables, AAVE's own return included.
    # Joined (not column-assigned) so rows only these columns have, like r_aave, are kept.
    usdc = usdc.join(ols_table(w, "target", {"(U3) next week": ["r_aave", "r_eth", "r_btc", "loan_g"] + [n for _, n in BUCKETS]}),
                     how="outer")
    v4 = ols_table(w, "r_aave", {"(V1) V4 dummy": base + ["v4"], "(V2) + loans x V4": base + ["v4", "loan_x_v4"]})
    v4 = v4.join(ols_table(w, "target", {"(V3) next week": ["r_aave", "r_eth", "r_btc", "loan_g", "v4", "loan_x_v4"]}), how="outer")
    o = oos(w, {"U: + USDC buckets": MARKET + ["loan_g"] + [n for _, n in BUCKETS],
                "V: + V4 dummy": MARKET + ["loan_g", "v4", "loan_x_v4"]})
    mom = momentum(w)
    bucket_weeks = {n: int(w[n].sum()) for _, n in BUCKETS}
    v4_weeks = int(w["v4"].sum())

    for name, df in [("check", check), ("usdc", usdc), ("v4", v4), ("oos", o), ("momentum", mom)]:
        df.to_csv(PROCESSED / f"extensions_{name}.csv", float_format="%.6g")
    usdc_desc = w["usdc_borrow"].describe()
    with open(REPORTS / "extensions.md", "w") as fh:
        fh.write("# Extensions after the presentation\n\nGenerated by `python -m aave_pipeline.forecast.extensions`.\n\n")
        fh.write(f"USDC borrow rate (Ethereum Core v3, weekly mean): mean {usdc_desc['mean']:.4f}, min {usdc_desc['min']:.4f}, "
                 f"max {usdc_desc['max']:.4f}. Weeks above 4% / 6% / 8%: {bucket_weeks}. V4 weeks: {v4_weeks}.\n\n")
        for title, df in [("Check: Table 9 (3) rebuilt", check), ("USDC buckets", usdc), ("V4 dummy", v4),
                          ("Out of sample (walk-forward, OLS)", o), ("Momentum look-back", mom)]:
            d = df.copy()
            d.index = [' '.join(map(str, i)).strip() if isinstance(i, tuple) else str(i) for i in d.index]
            fh.write(f"## {title}\n\n{md_table(d)}\n\n")
    print(open(REPORTS / "extensions.md").read())


if __name__ == "__main__":
    main()
