"""Weekly regression panel (paper outline Section 5.1).

One row per week, dated by the Sunday 00:00 UTC cutoff S_t that ends it.

Observability rule (reports/data_dictionary.md): a row dated S_t may use
  * stocks (balances, prices, rates in force) dated up to S_t, and
  * flows and daily averages (revenue, average rates) dated up to S_t - 1 day,
    because a flow dated D covers the day starting at D 00:00.
So the "week t" flow window is the seven days S_{t-1} .. S_t - 1.

Columns
  r_aave, r_btc, r_eth   log return over week t (S_{t-1} -> S_t)
  target                 r_aave of week t+1 (S_t -> S_{t+1}); the thing H4 forecasts
  all other columns      features known at S_t (see FEATURES for the families)

Lending balances are measured in tokens: week-on-week growth of a quantity
index that values every pool at its price one week earlier (a chain-linked
Laspeyres quantity index). Only pools present at both cutoffs count, so a
new chain or version entering the panel does not show up as growth.
"""
from __future__ import annotations

import io

import numpy as np
import pandas as pd

from ..config import PROCESSED, REFERENCE
from ..transform.common import load_raw

START = pd.Timestamp("2023-02-12")  # first Sunday after Ethereum v3 Core went live (2023-01-28) plus one week
AAVE_SUPPLY = 16_000_000  # fixed total supply: price x supply = fully diluted value
BUYBACK_ON, BUYBACK_OFF = pd.Timestamp("2025-04-09"), pd.Timestamp("2026-04-19")

MARKET = ["r_aave", "r_btc", "r_eth", "mom4_aave", "vol4_aave"]
# supply_g (deposit growth) is built but not a feature: utilization = loans / deposits, so d_util is almost exactly
# a multiple of loan_g - supply_g, and with all three in M2 the VIFs were 600-2,100.
LENDING = ["loan_g", "d_util", "d_borrow_apr"]
REVENUE = ["rev_surprise", "gho_flow", "buyback"]
LEVERAGE = ["steth_spread"]
MACRO = ["d_tbill", "usdc_minus_tbill", "stable_g", "reg_enforcement", "reg_clarity"]
FEATURES = {"market": MARKET, "lending": LENDING, "revenue": REVENUE, "leverage": LEVERAGE, "macro": MACRO}
FUNDAMENTALS = LENDING + REVENUE + LEVERAGE + MACRO
# Size measures for H2 (one per model): loans vs. TVL, both in tokens; TVL in dollars for comparison.
SIZE = ["loan_g", "tvl_tok_g", "tvl_usd_g"]


def sundays(end: pd.Timestamp) -> pd.DatetimeIndex:
    return pd.date_range(START - pd.Timedelta(weeks=5), end, freq="W-SUN")


# ---- lending: token quantity indexes ---------------------------------------

def _pool_frame(panel: pd.DataFrame, cutoffs) -> pd.DataFrame:
    keys = ["chain", "version", "market", "asset"]
    p = panel.loc[panel["date"].isin(cutoffs), ["date", *keys, "supplied_qty", "borrowed_qty", "price_usd"]].copy()
    p["tvl_qty"] = p["supplied_qty"] - p["borrowed_qty"]
    return p.set_index(["date", *keys]).sort_index()


def quantity_growth(panel: pd.DataFrame, cutoffs: pd.DatetimeIndex) -> pd.DataFrame:
    """Log growth of borrowed, supplied and TVL token quantities between consecutive cutoffs.

    Each pool is valued at its own price at the earlier cutoff. Pools missing a
    quantity or that price at either cutoff are left out of that week's pair.
    Also returns aggregate utilization at both ends of the pair (same pool set).
    """
    p = _pool_frame(panel, cutoffs)
    rows = []
    for prev, cur in zip(cutoffs[:-1], cutoffs[1:]):
        try:
            a, b = p.loc[prev], p.loc[cur]
        except KeyError:
            continue
        j = a.add_suffix("_0").join(b.add_suffix("_1"), how="inner")
        j = j[j["price_usd_0"].notna() & (j["price_usd_0"] > 0)]
        out = {"date": cur}
        for q in ["borrowed_qty", "supplied_qty", "tvl_qty"]:
            ok = j[f"{q}_0"].notna() & j[f"{q}_1"].notna()
            v0 = (j.loc[ok, f"{q}_0"] * j.loc[ok, "price_usd_0"]).sum()
            v1 = (j.loc[ok, f"{q}_1"] * j.loc[ok, "price_usd_0"]).sum()
            out[q] = np.log(v1 / v0) if v0 > 0 and v1 > 0 else np.nan
        ok = j[["borrowed_qty_0", "borrowed_qty_1", "supplied_qty_0", "supplied_qty_1"]].notna().all(axis=1)
        w = j.loc[ok, "price_usd_0"]
        out["util_0"] = (j.loc[ok, "borrowed_qty_0"] * w).sum() / (j.loc[ok, "supplied_qty_0"] * w).sum()
        out["util_1"] = (j.loc[ok, "borrowed_qty_1"] * w).sum() / (j.loc[ok, "supplied_qty_1"] * w).sum()
        out["pools"] = int(ok.sum())
        rows.append(out)
    g = pd.DataFrame(rows).set_index("date")
    return pd.DataFrame({"loan_g": g["borrowed_qty"], "supply_g": g["supplied_qty"], "tvl_tok_g": g["tvl_qty"],
                         "d_util": g["util_1"] - g["util_0"], "n_pools": g["pools"]})


def weekly_flow_mean(daily: pd.Series, cutoffs: pd.DatetimeIndex) -> pd.Series:
    """Mean of a daily flow/average series over S_{t-1} .. S_t - 1 for each cutoff S_t."""
    daily = daily.dropna()
    out = {}
    for prev, cur in zip(cutoffs[:-1], cutoffs[1:]):
        w = daily[(daily.index >= prev) & (daily.index < cur)]
        out[cur] = w.mean() if len(w) >= 5 else np.nan
    return pd.Series(out)


def weekly_flow_sum(daily: pd.Series, cutoffs: pd.DatetimeIndex) -> pd.Series:
    """Sum over the seven flow days of week t; missing if any day is missing."""
    out = {}
    for prev, cur in zip(cutoffs[:-1], cutoffs[1:]):
        w = daily.reindex(pd.date_range(prev, cur - pd.Timedelta(days=1)))
        out[cur] = w.sum() if w.notna().all() else np.nan
    return pd.Series(out)


def borrow_rate_daily(panel: pd.DataFrame) -> pd.Series:
    """Borrow-weighted average variable borrow APR across all pools, per day (GHO excluded: its rate is set by governance)."""
    p = panel[panel["borrow_apr"].notna() & panel["borrowed_usd"].gt(0) & ~panel["asset"].str.upper().str.contains("GHO")]
    w = p["borrowed_usd"]
    return (p["borrow_apr"] * w).groupby(p["date"]).sum() / w.groupby(p["date"]).sum()


def usdc_supply_apy_daily(panel: pd.DataFrame) -> pd.Series:
    """Supply APY of USDC on Ethereum Core (v2 until v3 Core went live on 2023-01-28, v3 after)."""
    u = panel[(panel["chain"] == "Ethereum") & (panel["market"] == "Core") & (panel["asset"] == "USDC")]
    v3 = u[u["version"] == "v3"].set_index("date")["supply_apy"]
    v2 = u[u["version"] == "v2"].set_index("date")["supply_apy"]
    return v3.combine_first(v2[v2.index < "2023-01-28"])


# ---- external series (cached raw responses) ---------------------------------

def tbill_daily() -> pd.Series:
    """3-month T-bill secondary market rate (FRED DTB3), as a fraction. Business days only."""
    text, _ = load_raw("fred", "DTB3")
    d = pd.read_csv(io.StringIO(text))
    d.columns = ["date", "v"]
    d["date"] = pd.to_datetime(d["date"])
    return pd.to_numeric(d["v"], errors="coerce").div(100).set_axis(d["date"]).dropna()


def stablecoin_daily(name: str) -> pd.Series:
    payload, _ = load_raw("defillama", f"stablecoins_{name}")
    s = pd.Series({pd.Timestamp(int(r["date"]), unit="s"): r["totalCirculatingUSD"].get("peggedUSD") for r in payload})
    return s.astype(float).sort_index()


def last_on_or_before(daily: pd.Series, cutoffs, lag_days: int) -> pd.Series:
    """Value of a daily series at the latest date <= S_t - lag_days (business-day series such as T-bills)."""
    daily = daily.dropna().sort_index()
    idx = daily.index.searchsorted(cutoffs - pd.Timedelta(days=lag_days), side="right") - 1
    vals = [daily.iloc[i] if i >= 0 else np.nan for i in idx]
    return pd.Series(vals, index=cutoffs)


# ---- assemble -----------------------------------------------------------------

def build(panel=None, prices=None, chains=None, spread=None, tbill=None, stables=None, gho=None) -> pd.DataFrame:
    panel = pd.read_parquet(PROCESSED / "pool_panel.parquet") if panel is None else panel
    prices = pd.read_parquet(PROCESSED / "daily_prices.parquet") if prices is None else prices
    chains = pd.read_csv(PROCESSED / "protocol_chain_daily.csv", parse_dates=["date"]) if chains is None else chains
    spread = pd.read_csv(PROCESSED / "h5_spread.csv", parse_dates=["date"]) if spread is None else spread
    tbill = tbill_daily() if tbill is None else tbill
    stables = stablecoin_daily("all") if stables is None else stables
    gho = stablecoin_daily("gho") if gho is None else gho

    px = prices.set_index("date")[["aave_usd", "btc_usd", "eth_usd"]]
    end = px.index.max()
    cut = sundays(end)
    w = pd.DataFrame(index=cut)
    w.index.name = "date"

    # market
    lp = np.log(px.reindex(cut))
    for c, k in [("aave_usd", "aave"), ("btc_usd", "btc"), ("eth_usd", "eth")]:
        w[f"r_{k}"] = lp[c].diff()
    w["mom4_aave"] = lp["aave_usd"] - lp["aave_usd"].shift(4)
    daily_r = np.log(px["aave_usd"]).diff()
    w["vol4_aave"] = [daily_r[(daily_r.index > c - pd.Timedelta(days=28)) & (daily_r.index <= c)].std() * np.sqrt(365)
                      for c in cut]
    w["target"] = w["r_aave"].shift(-1)

    # lending (stocks at the cutoffs)
    w = w.join(quantity_growth(panel, cut))
    w["d_borrow_apr"] = weekly_flow_mean(borrow_rate_daily(panel), cut).diff()

    # dollar TVL from DefiLlama, the measure most dashboards report (stock at S_t)
    tvl = chains.groupby("date")["tvl_usd"].sum(min_count=1)
    w["tvl_usd_g"] = np.log(tvl.reindex(cut)).diff()
    # the same in dollars for loans and deposits, to show how much of their movement is just prices
    w["loan_usd_g"] = np.log(chains.groupby("date")["borrowed_usd"].sum(min_count=1).reindex(cut)).diff()
    w["supply_usd_g"] = np.log(chains.groupby("date")["supplied_usd"].sum(min_count=1).reindex(cut)).diff()

    # revenue: change in weekly protocol revenue, scaled by fully diluted value a week earlier
    rev = chains.groupby("date")["revenue_usd"].sum(min_count=1)
    rev_w = weekly_flow_sum(rev, cut)
    w["revenue_usd"] = rev_w
    w["rev_surprise"] = rev_w.diff() / (px["aave_usd"].reindex(cut).shift(1) * AAVE_SUPPLY)
    # GHO: net minting over the week as a share of Aave's loans a week earlier. Supply is zero before
    # GHO launched (15 Jul 2023), so this needs no special case, unlike log growth from near zero.
    gho_sup = last_on_or_before(gho, cut, 1).where(cut >= gho.index.min(), 0.0)
    loans_usd = chains.groupby("date")["borrowed_usd"].sum(min_count=1).reindex(cut)
    w["gho_flow"] = gho_sup.diff() / loans_usd.shift(1)
    w["buyback"] = ((cut >= BUYBACK_ON) & (cut < BUYBACK_OFF)).astype(float)

    # leverage: stETH yield minus WETH borrow rate, averaged over the flow days of week t
    w["steth_spread"] = weekly_flow_mean(spread.set_index("date")["spread"], cut)

    # macro
    tb = last_on_or_before(tbill, cut, 1)
    w["tbill"] = tb
    w["d_tbill"] = tb.diff()
    w["usdc_minus_tbill"] = weekly_flow_mean(usdc_supply_apy_daily(panel), cut) - tb
    w["stable_g"] = np.log(last_on_or_before(stables, cut, 1)).diff()
    ev = pd.read_csv(REFERENCE / "regulatory_events.csv", parse_dates=["date"])
    for kind in ["enforcement", "clarity"]:
        days = ev.loc[ev["type"] == kind, "date"]
        w[f"reg_{kind}"] = [float(((days >= p) & (days < c)).any()) for p, c in zip([pd.NaT, *cut[:-1]], cut)]

    w = w[w.index >= START].copy()
    w["quarter"] = w.index.to_period("Q").astype(str)
    return w.reset_index()


def save(w: pd.DataFrame):
    w.to_parquet(PROCESSED / "weekly_panel.parquet", index=False)
    w.to_csv(PROCESSED / "weekly_panel.csv", index=False, float_format="%.10g")
