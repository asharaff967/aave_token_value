"""Write reports/forecasting.md, its chart and the result CSVs (paper outline Sections 5-7)."""
from __future__ import annotations

from datetime import datetime, timezone

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .. import charts  # noqa: F401  (applies the project's chart style)
from ..charts import INK2, LINE_A, LINE_B
from ..config import CHARTS, PROCESSED, REPORTS
from . import models, stats
from .weekly import FEATURES, FUNDAMENTALS, MARKET

LABEL = {
    "r_aave": "AAVE return, week t", "r_btc": "BTC return, week t", "r_eth": "ETH return, week t",
    "mom4_aave": "AAVE 4-week momentum", "vol4_aave": "AAVE realized volatility (28 days, annualized)",
    "loan_g": "Loan growth, tokens", "supply_g": "Net supplied flows (supply growth, tokens)",
    "tvl_tok_g": "TVL growth, tokens", "tvl_usd_g": "TVL growth, dollars (DefiLlama)",
    "loan_usd_g": "Loan growth, dollars (DefiLlama)", "supply_usd_g": "Supply growth, dollars (DefiLlama)",
    "d_util": "Change in utilization", "d_borrow_apr": "Change in average borrow rate",
    "rev_surprise": "Revenue surprise (Δ weekly revenue / FDV)", "gho_flow": "GHO net minting / Aave loans",
    "buyback": "Buyback period (dummy)", "steth_spread": "stETH yield − WETH borrow rate",
    "d_tbill": "Change in 3-month T-bill", "usdc_minus_tbill": "USDC supply APY − T-bill",
    "stable_g": "Stablecoin supply growth", "reg_enforcement": "Regulatory enforcement week (dummy)",
    "reg_clarity": "Regulatory clarity week (dummy)", "target": "AAVE return, week t+1 (target)",
}


def f(x, d=3):
    return "" if pd.isna(x) else f"{x:.{d}f}"


def pct(x, d=1):
    return "" if pd.isna(x) else f"{x * 100:.{d}f}%"


def md_table(df: pd.DataFrame, fmt: dict | None = None, index=True) -> str:
    fmt = fmt or {}
    d = df.reset_index() if index else df
    cols = list(d.columns)
    out = ["| " + " | ".join(map(str, cols)) + " |", "|" + "---|" * len(cols)]
    for _, r in d.iterrows():
        out.append("| " + " | ".join(fmt.get(c, lambda v: v if isinstance(v, str) else f(v))(r[c]) for c in cols) + " |")
    return "\n".join(out)


def p_star(p):
    return "" if pd.isna(p) else f"{p:.3f}" + ("***" if p < .01 else "**" if p < .05 else "*" if p < .1 else "")


def chart_cumulative(p: pd.DataFrame, path):
    """Figure 3: cumulative squared-error gap. Rising = M2 beating M1 (or the mean) over time."""
    y = p["target"]
    fig, ax = plt.subplots(figsize=(10, 4.2))
    for col, bench, color, label in [("M2_ridge", "M1_ridge", LINE_A, "M2 vs. M1, Ridge"),
                                     ("M2_ols", "M1_ols", LINE_B, "M2 vs. M1, OLS"),
                                     ("M1_ols", "M0_mean", INK2, "M1 vs. historical mean, OLS")]:
        gap = ((y - p[bench]) ** 2 - (y - p[col]) ** 2).cumsum()
        ax.plot(p["date"], gap, color=color, linewidth=1.4, label=label, linestyle="--" if bench == "M0_mean" else "-")
    ax.axhline(0, color=INK2, linewidth=0.8)
    ax.set_title("Cumulative squared-error gap on test weeks (above 0 = the first model forecasts better)")
    ax.legend(frameon=False, fontsize=9, loc="lower left")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


R2_BARS = [("M1_ols", "M1: market only (OLS)"), ("L_ols", "L: market + loan growth (OLS)"),
           ("T_ols", "T: market + TVL growth (OLS)"), ("M2_ols", "M2: + all fundamentals (OLS)"),
           ("M2_ridge", "M2: + all fundamentals (Ridge)"), ("M2_lasso", "M2: + all fundamentals (Lasso)")]


def chart_r2(scores: pd.DataFrame, path):
    """R²_oos by model, against the historical mean (0 = no better than guessing the average)."""
    names = [lab for _, lab in R2_BARS][::-1]
    vals = [scores.loc[m, "R2_oos"] for m, _ in R2_BARS][::-1]
    fig, ax = plt.subplots(figsize=(9, 3.6))
    colors = [LINE_A if "M2" in n else INK2 for n in names]
    ax.barh(names, vals, color=colors, height=0.6)
    for i, v in enumerate(vals):
        ax.text(v - 0.01 if v < -0.005 else 0.01, i, f"{v * 100:.1f}%", va="center",
                ha="right" if v < -0.005 else "left", fontsize=9)
    ax.axvline(0, color=INK2, linewidth=0.9)
    ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v * 100:.0f}%"))
    ax.grid(axis="x"); ax.grid(axis="y", visible=False)
    ax.set_xlim(min(vals) * 1.25, 0.08)
    ax.set_title("Out-of-sample R² against the historical mean (above 0 = beats it)")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def write(w, preds, picks, scores, comps, reg, hist, h3, robust, daily, nxt, prices):
    REPORTS.mkdir(exist_ok=True)
    CHARTS.mkdir(exist_ok=True)
    preds.to_csv(PROCESSED / "forecast_predictions.csv", index=False, float_format="%.8g")
    scores.to_csv(PROCESSED / "forecast_scores.csv", float_format="%.8g")
    comps.to_csv(PROCESSED / "forecast_tests.csv", float_format="%.8g")
    hist.to_csv(PROCESSED / "historical_regressions.csv", float_format="%.8g")
    robust.to_csv(PROCESSED / "forecast_robustness.csv", float_format="%.8g")
    daily.to_csv(PROCESSED / "daily_revenue_check.csv", float_format="%.8g")
    picks.to_csv(PROCESSED / "forecast_lasso_selection.csv", index=False)
    pd.DataFrame([{"test": "H3 block = 0 (Wald, HAC)", "chi2": h3["chi2"], "df": h3["df"], "p": h3["p"]}]).to_csv(
        PROCESSED / "historical_h3_test.csv", index=False, float_format="%.8g")
    chart_cumulative(preds, CHARTS / "f3_cumulative_sse_gap.png")
    chart_r2(scores, CHARTS / "f5_r2_oos_by_model.png")

    usable = w.dropna(subset=["target"])
    n_test, q0, q1 = len(preds), preds["quarter"].min(), preds["quarter"].max()
    L = [f"# Forecasting and pricing-model results (H2, H3, H4)", "",
         f"Rebuilt {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC by `make models` from `data/processed/`. "
         "Code: `src/aave_pipeline/forecast/`. Weekly panel: `data/processed/weekly_panel.csv`.", "",
         f"Sample: {len(w)} weeks ending Sunday 00:00 UTC, {w['date'].min():%d %b %Y} to {w['date'].max():%d %b %Y}; "
         f"{len(usable)} have a realized next-week return. Walk-forward test weeks: {n_test} "
         f"({q0} to {q1}, {preds['quarter'].nunique()} quarterly folds, first training window ends 31 Dec 2023).", ""]

    # headline
    L += ["## Headline", "",
          f"- **H4 (forecasting): not supported.** No estimated model beats the historical-mean forecast out of sample. "
          f"With OLS, M1 scores R²ₒₛ = {pct(scores.loc['M1_ols', 'R2_oos'], 1)} and M2 {pct(scores.loc['M2_ols', 'R2_oos'], 1)}. "
          f"Lasso drops every feature in every fold, so it reproduces the historical mean (0.0%); Ridge shrinks almost as far "
          f"(M2 {pct(scores.loc['M2_ridge', 'R2_oos'], 2)}). Only the zero forecast is positive "
          f"({pct(scores.loc['M0_zero', 'R2_oos'], 1)}), because training windows had a positive average return and test weeks did not. "
          f"M2 does not beat M1 (Clark-West p = {f(comps.loc['M2 vs. M1 (ridge)', 'CW_p'])} with Ridge).",
          f"- **H2 (loans vs. TVL): weak support in sample, none out of sample.** In the historical regression, loan growth in tokens "
          f"has t = {f(hist.loc['L (loans, tokens)', 't_loan_g'], 2)} (5% level) and TVL growth in tokens t = {f(hist.loc['T (TVL, tokens)', 't_tvl_tok_g'], 2)} (10% level); "
          f"dollar TVL also reaches t = {f(hist.loc['T$ (TVL, dollars)', 't_tvl_usd_g'], 2)} but mainly by taking over part of ETH's coefficient "
          f"(β_ETH falls from {f(hist.loc['Baseline', 'beta_eth'], 2)} to {f(hist.loc['T$ (TVL, dollars)', 'beta_eth'], 2)}). "
          f"With both in, neither is significant (t = {f(hist.loc['L + T', 't_loan_g'], 2)} and {f(hist.loc['L + T', 't_tvl_tok_g'], 2)}). "
          f"Out of sample the loans model is not significantly better than the TVL model "
          f"(DM p = {f(comps.loc['L vs. T (H2)', 'DM_p'])}).",
          f"- **H3 (explaining past returns): weak.** ETH explains about {pct(hist.loc['Baseline', 'adj_R2'], 0)} of weekly AAVE moves. "
          f"Adding the six fundamentals raises adjusted R² by {f(hist.loc['H3 block', 'd_adj_R2'] * 100, 1)} points; "
          f"joint Wald χ²({h3['df']}) = {f(h3['chi2'], 2)}, p = {f(h3['p'])} (significant at 10%, not 5%).",
          "- **Reading (slide 15, pre-registered):** this is the *no difference* outcome. AAVE trades like a higher-beta ETH, "
          "and whatever lending data say is priced within the week or is too small to detect in about 150 test weeks.", ""]

    # Table 1
    cols = ["target"] + MARKET + FUNDAMENTALS + ["supply_g", "tvl_tok_g", "tvl_usd_g"]
    t1 = usable[cols].describe().T[["count", "mean", "std", "min", "50%", "max"]]
    t1["AR(1)"] = [usable[c].autocorr(1) for c in cols]
    t1.index = [f"{LABEL[c]} (`{c}`)" for c in cols]
    L += ["## Table 1. Summary statistics, weekly", "", md_table(t1.rename_axis("Variable"),
          {"count": lambda v: f"{v:.0f}", **{c: (lambda v: f"{v:.4g}") for c in ["mean", "std", "min", "50%", "max"]}}), "",
          "Returns are log returns. Rates and spreads are annual fractions. Lending balances are token quantities valued at "
          "the previous week's prices (chain-linked), so a new chain entering does not count as growth.", ""]

    # Table 2
    dollars = ["tvl_usd_g", "loan_usd_g", "supply_usd_g"]
    tokens = ["tvl_tok_g", "loan_g", "supply_g"]
    rows = []
    for c in dollars + tokens:
        r2 = stats.nw_ols(usable[c], usable[["r_eth"]]).rsquared
        rows.append({"Measure": LABEL[c], "R² on ETH return": r2})
    t2 = pd.DataFrame(rows)
    v_all = stats.vif(usable[["r_eth", *dollars]])["tvl_usd_g"]
    v_ours = stats.vif(usable[["r_eth", "loan_g", "rev_surprise"]])
    L += ["## Table 2. Why we measure in tokens", "", md_table(t2, index=False), "",
          f"Variance inflation: TVL growth in a model with ETH and all three dollar size measures has VIF {v_all:,.0f} "
          f"(TVL = supplied − borrowed, so the three are nearly an identity). The design we use, ETH + loan growth in tokens + "
          f"revenue surprise, has a largest VIF of {v_ours.max():.2f}.", "",
          f"Correlation of weekly TVL and loan growth: {f(usable['tvl_usd_g'].corr(usable['loan_usd_g']), 2)} in dollars, "
          f"{f(usable['tvl_tok_g'].corr(usable['loan_g']), 2)} in tokens. In tokens the three size measures still move together "
          "(deposits fund loans), which is why each model holds one size measure.", ""]
    vif_rows = []
    for name, cols_ in [("M1, forecast (market only)", models.MODELS["M1"]),
                        ("M2, forecast (market + fundamentals)", models.MODELS["M2"]),
                        ("L, forecast (M1 + loan growth)", models.MODELS["L"]),
                        ("T, forecast (M1 + TVL growth, tokens)", models.MODELS["T"]),
                        ("T$, forecast (M1 + TVL growth, dollars)", models.MODELS["T_usd"]),
                        ("Same-week regression: ETH, BTC + six fundamentals", ["r_eth", "r_btc", *models.H3_BLOCK]),
                        ("Same-week regression: ETH, BTC + loans + TVL (tokens)", ["r_eth", "r_btc", "loan_g", "tvl_tok_g"]),
                        ("M2 with deposit growth added (not used)", models.MODELS["M2"] + ["supply_g"])]:
        v = stats.vif(usable[cols_])
        vif_rows.append({"Feature set": name, "features": len(cols_), "largest VIF": f"{v.max():,.2f}",
                         "on": LABEL[v.idxmax()]})
    L += ["**Collinearity of the model inputs.** Largest variance inflation factor in each feature set.", "",
          md_table(pd.DataFrame(vif_rows), {"features": lambda v: f"{v:.0f}"}, index=False), "",
          "Deposit growth is left out of every model: utilization is loans ÷ deposits, so the change in utilization is "
          "almost exactly a multiple of loan growth minus deposit growth.", ""]

    # Table 3
    t3 = hist[["n", "adj_R2", "d_adj_R2", "beta_eth", "t_eth", "beta_btc", "t_btc"]].copy()
    for v, lab in [("loan_g", "γ loans"), ("tvl_tok_g", "γ TVL tok"), ("tvl_usd_g", "γ TVL $")]:
        t3[f"{lab} (per sd)"] = hist.get(f"gamma_{v}_per_sd")
        t3[f"t {lab}"] = hist.get(f"t_{v}")
    L += ["## Table 3. Historical regressions (H2, H3)", "",
          "r(AAVE, t) = α + β₁ r(ETH, t) + β₂ r(BTC, t) + γ g(t) + ε(t), same week, Newey-West standard errors (4 lags). "
          "γ per sd = effect on the weekly AAVE log return of a one-standard-deviation move in g.", "",
          md_table(t3, {"n": lambda v: f"{v:.0f}"}), "",
          f"H3 block = {', '.join(f'`{c}`' for c in models.H3_BLOCK)}. Joint test that all six are zero: "
          f"Wald χ²({h3['df']}) = {f(h3['chi2'], 2)}, p = {f(h3['p'])}.", "",
          md_table(h3["coefs"].rename(index=LABEL).rename_axis("Feature"), {"p": p_star}), ""]

    # Table 4
    t4 = scores.copy()
    L += ["## Table 4. Out-of-sample scores (H4)", "",
          f"{n_test} test weeks. R²ₒₛ against the historical mean of the training window (Campbell-Thompson); "
          "above 0 beats it. PT p = Pesaran-Timmermann test that the forecast sign predicts the actual sign "
          "(blank when a model always forecasts the same sign).", "",
          md_table(t4, {"R2_oos": lambda v: pct(v, 2), "R2_oos_vs_zero": lambda v: pct(v, 2), "hit_rate": lambda v: pct(v, 1),
                        "PT_p": p_star, "n": lambda v: f"{v:.0f}", "RMSE": lambda v: f(v, 4), "MAE": lambda v: f(v, 4)}), "",
          "M0 = historical mean (or zero). M1 = market data only: lagged AAVE, BTC and ETH returns, 4-week momentum, volatility. "
          "M2 = M1 plus every Aave and macro feature. L / T / T$ = M1 plus one size measure. "
          "Ridge and Lasso penalties are tuned by time-series cross-validation inside each training window.", ""]
    if len(picks):
        share = picks.drop(columns=["quarter", "n_train"]).mean().sort_values(ascending=False)
        kept = share[share > 0]
        L += [(f"Lasso kept {len(kept)} of {len(share)} M2 features in at least one fold "
               f"(share of folds: {', '.join(f'{k} {v:.0%}' for k, v in kept.items())})." if len(kept) else
               f"Lasso dropped all {len(share)} M2 features in all {len(picks)} folds: cross-validation inside every "
               "training window preferred the historical mean to any feature."), ""]

    # Table 5
    L += ["## Table 5. Forecast comparisons", "",
          "One-sided p-values for the hypothesis that the first-named model forecasts better than the second. "
          "Diebold-Mariano with the Harvey-Leybourne-Newbold correction, as planned; because M2 nests M1, "
          "Clark-West (2007) is the correct test for those rows (DM is biased toward the smaller model when models are nested).", "",
          md_table(comps.drop(columns=["better_if_positive"]), {"DM_p": p_star, "CW_p": p_star, "n": lambda v: f"{v:.0f}"}), "",
          "![Figure 3](charts/f3_cumulative_sse_gap.png)", "", "![R² by model](charts/f5_r2_oos_by_model.png)", ""]

    # Table 6
    L += ["## Table 6. Regime stability (R²ₒₛ by regime)", "",
          "Bull/bear is set at each forecast origin from ETH's trailing 13-week return, so it uses no future data.", "",
          md_table(reg, {"weeks": lambda v: f"{v:.0f}", **{c: (lambda v: pct(v, 2)) for c in reg.columns if c != "weeks"}}), ""]

    # Table 7
    L += ["## Table 7. Robustness (Section 7)", "",
          "Each row changes one choice. R²ₒₛ against the historical mean; CW p is Clark-West for M2 vs. M1 with Ridge.", "",
          md_table(robust, {"weeks": lambda v: f"{v:.0f}", "CW_p_ridge": p_star,
                            **{c: (lambda v: pct(v, 2)) for c in robust.columns if c.startswith("R2")}}), "",
          "**Daily revenue-surprise check.** AAVE's log return over the 1 or 3 days after a revenue day, on that day's "
          "revenue surprise (scaled by FDV, standardized), with ETH and BTC returns over the same window as controls; "
          "HAC standard errors. Harré et al. find most of the price response within 3 days.", "",
          md_table(daily.rename(columns={"coef_per_sd": "AAVE return per 1 sd surprise"}).reset_index(), index=False, fmt=
                   {"horizon_days": lambda v: f"{v:.0f}", "n_days": lambda v: f"{v:.0f}", "AAVE return per 1 sd surprise": lambda v: pct(v, 2), "p": p_star}), ""]

    # next week
    last_px = prices.set_index("date")["aave_usd"].get(nxt["origin"].iloc[0])
    nxt = nxt.assign(implied_price=lambda d: last_px * np.exp(d["forecast_log_return"]))
    L += ["## Next-week forecast (slide 13's implied price)", "",
          f"Fitted on all {len(usable)} weeks with a realized return; origin {nxt['origin'].iloc[0]:%d %b %Y}, AAVE ${last_px:,.2f}. "
          "P̂ = P · exp(r̂). Shown to illustrate the method, not as a trading signal: Table 4 says these forecasts carry no skill.", "",
          md_table(nxt[["model", "forecast_log_return", "implied_price"]],
                   {"forecast_log_return": lambda v: pct(v, 2), "implied_price": lambda v: f"${v:,.2f}"}, index=False), ""]

    L += ["## Notes and limits", "",
          "- Liquidations are not in the feature set: they need the Aave subgraphs (Graph API key), and `data/raw/` is not in this checkout.",
          "- Which pools define utilization and rates is still open with the professor. Here: utilization over every pool in the panel; "
          "the borrow rate is the borrow-weighted average across all pools except GHO; the USDC rate is Ethereum Core.",
          "- Revenue is DefiLlama's protocol revenue (all chains), not our pool estimate, because it starts earlier and includes non-interest fees.",
          "- The regulatory dummies have 2 enforcement and 4 clarity weeks in the sample; they cannot carry much weight.",
          f"- Families: " + "; ".join(f"{k}: {', '.join(v)}" for k, v in FEATURES.items()) + ".", ""]
    (REPORTS / "forecasting.md").write_text("\n".join(L))
