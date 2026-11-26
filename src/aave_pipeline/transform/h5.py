"""H5 borrow-and-stake: the stETH yield vs. WETH borrow rate spread, and capacity ΔB.

Definitions (working definitions; check against the research outline):

    spread_t   = stETH staking yield_t − WETH variable borrow APR_t
    U_be       = the utilization at which the WETH borrow rate equals the stETH yield,
                 from the reserve's own rate curve in force on that date
    ΔB_t       = (U_be − U_t) × WETH supplied_t

ΔB is the extra WETH that could be borrowed from the pool, with deposits held
fixed, before the borrow rate climbs to the staking yield and the spread is
gone. A negative ΔB is the WETH that would have to be repaid to reopen it.
Everything is an annual rate (APR); nothing here is forward filled.
"""
from __future__ import annotations

import pandas as pd

from ..config import H5_V3_FROM

def borrow_rate(u: float, c: dict) -> float:
    """Aave's kinked variable-rate model: slope1 up to the optimal utilization, slope2 after it."""
    if u <= c["u_opt"]:
        return c["base"] + c["slope1"] * u / c["u_opt"]
    return c["base"] + c["slope1"] + c["slope2"] * (u - c["u_opt"]) / (1 - c["u_opt"])


def breakeven_utilization(y: float, c: dict) -> float:
    """Utilization at which the borrow rate equals y. 0 if even an empty pool charges more; 1 if a full one charges less."""
    if y <= c["base"]:
        return 0.0
    if y <= c["base"] + c["slope1"]:
        return c["u_opt"] * (y - c["base"]) / c["slope1"]
    return min(1.0, c["u_opt"] + (1 - c["u_opt"]) * (y - c["base"] - c["slope1"]) / c["slope2"])


def steth_yield(payload: dict, log) -> pd.DataFrame:
    """Daily stETH yield from DefiLlama, raw and as a trailing 7-day median.

    Lido quotes a 7-day average; a median is used instead so one bad day (DefiLlama
    shows single days at 10–15%) cannot move the week.
    """
    d = pd.DataFrame(payload["data"])
    d["date"] = pd.to_datetime(d["timestamp"]).dt.tz_localize(None).dt.normalize()
    raw = d.groupby("date")["apy"].last() / 100
    full = raw.reindex(pd.date_range(raw.index.min(), raw.index.max(), freq="D"))
    avg = full.rolling(7, min_periods=5).median()  # missing days stay missing, never filled
    log.missing_days("DefiLlama yields", "Lido stETH yield", raw.index)
    spikes = full[(full - avg).abs() > 0.02].dropna()
    if len(spikes):
        shown = ", ".join(f"{t:%Y-%m-%d} ({v * 100:.1f}%)" for t, v in spikes.items())
        log.add("DefiLlama yields", "Lido stETH yield",
                f"{len(spikes)} one-day spike(s) more than 2 points from the 7-day median: {shown}",
                "Kept in steth_yield_raw; the spread uses the 7-day median")
    return pd.DataFrame({"steth_yield_raw": full, "steth_yield_7d": avg}).rename_axis("date")


def weth_rows(panel: pd.DataFrame) -> pd.DataFrame:
    """Ethereum WETH, Core market: v2 before v3 had a full day of data, v3 from then on."""
    w = panel[(panel["chain"] == "Ethereum") & (panel["market"] == "Core") & (panel["asset"] == "WETH")
              & panel["version"].isin(["v2", "v3"])]
    cut = pd.Timestamp(H5_V3_FROM)
    w = w[((w["version"] == "v2") & (w["date"] < cut)) | ((w["version"] == "v3") & (w["date"] >= cut))]
    return w.set_index("date").sort_index()


def spread(panel: pd.DataFrame, y: pd.DataFrame, log) -> pd.DataFrame:
    w = weth_rows(panel)[["version", "borrow_apr", "utilization", "supplied_qty", "borrowed_qty"]]
    out = y.join(w.rename(columns={"borrow_apr": "weth_borrow_apr"}), how="inner")
    out["spread"] = out["steth_yield_7d"] - out["weth_borrow_apr"]
    n = out["spread"].isna().sum()
    if n:
        log.add("H5 spread", "stETH − WETH", f"{n} day(s) without both a 7-day yield and a borrow rate",
                "Left missing")
    return out.reset_index()


def capacity(panel: pd.DataFrame, y: pd.DataFrame, states: dict[pd.Timestamp, dict]) -> pd.DataFrame:
    """ΔB on each date, from that day's 00:00 UTC pool state and the on-chain rate curve.

    Utilization is Aave's own definition: debt / (debt + cash the pool holds).
    From v3.1 the cash is the pool's virtual balance; before that the aToken
    supply is the same denominator. The pool base is debt / utilization, so
    ΔB = (U_be − U) × base = debt × (U_be / U − 1).
    """
    w = weth_rows(panel)
    rows = []
    for date, st in sorted(states.items()):
        s = w.loc[date]
        debt = s["borrowed_qty"]
        u = debt / (debt + st["virtual_balance"]) if st["virtual_balance"] is not None else s["utilization"]
        yld = y.loc[date, "steth_yield_7d"]
        u_be = breakeven_utilization(yld, st)
        db = debt * (u_be / u - 1)
        rows.append({
            "date": date, "version": s["version"], "block": st["block"],
            "borrowed_weth": debt, "pool_base_weth": debt / u, "utilization": u,
            "u_opt": st["u_opt"], "base": st["base"], "slope1": st["slope1"], "slope2": st["slope2"],
            "max_rate": st["base"] + st["slope1"] + st["slope2"],
            "curve_rate_now": borrow_rate(u, st), "pool_rate_now": st["variable_rate"],
            "steth_yield_7d": yld, "spread_now": yld - st["variable_rate"],
            "breakeven_utilization": u_be, "delta_b_weth": db, "delta_b_usd": db * s["price_usd"],
            "delta_b_vs_borrowed": db / debt,
        })
    return pd.DataFrame(rows)
