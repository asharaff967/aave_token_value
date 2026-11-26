"""H5 borrow-and-stake worked example: spread history and capacity ΔB on three dates.

    make h5               (or: PYTHONPATH=src python -m aave_pipeline.h5 [--refresh])

fetch() downloads the stETH yield history and the on-chain WETH rate curve at
each H5 date (cached). build() needs no network: it reads the cache and the
processed pool panel, and writes data/processed/h5_*.csv, a chart and
reports/h5_borrow_and_stake.md. `make fetch` and `make build` run both steps too.
"""
from __future__ import annotations

import argparse
import calendar
import json
import time

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

from . import charts
from .config import H5_DATES, H5_V3_FROM, LIDO_STETH_POOL, PROCESSED, RAW, REPORTS, WETH_ETHEREUM
from .fetch import blocks, defillama, ethrpc
from .transform import h5
from .transform.common import GapLog

STETH_COLOR, WETH_COLOR = charts.LINE_A, charts.LINE_B


def _cutoffs() -> list[int]:
    return [calendar.timegm(time.strptime(d, "%Y-%m-%d")) for d in H5_DATES]


def fetch(refresh: bool = False):
    print("H5: Lido stETH yield (DefiLlama) and the WETH rate curve on each capacity date (Ethereum archive node)")
    defillama.yield_chart(LIDO_STETH_POOL, "lido_steth", refresh)
    found = blocks.daily_blocks("Ethereum", "ethereum", _cutoffs(), refresh)
    for ts, d in sorted(found.items()):
        ethrpc.weth_state_at(WETH_ETHEREUM, d["height"], ts, refresh)
    print(f"  rate curves cached for {len(found)} of {len(H5_DATES)} dates")


def _states() -> dict[pd.Timestamp, dict]:
    found = json.loads((RAW / "defillama_blocks" / "ethereum.json").read_text())["payload"]
    return {pd.Timestamp(ts, unit="s"): ethrpc.weth_state_at(WETH_ETHEREUM, found[str(ts)]["height"], ts)
            for ts in _cutoffs()}


def chart(sp: pd.DataFrame, cap: pd.DataFrame):
    d = sp.set_index("date")
    fig, axes = plt.subplots(2, 1, figsize=(11, 6.8), sharex=True, gridspec_kw={"height_ratios": [1.15, 1]})
    top, bot = axes
    top.plot(d.index, d["steth_yield_7d"], color=STETH_COLOR, linewidth=1.3, label="stETH staking yield (7-day median)")
    top.plot(d.index, d["weth_borrow_apr"], color=WETH_COLOR, linewidth=1.1, label="WETH variable borrow rate (daily average)")
    top.set_ylim(0, 0.10)
    top.yaxis.set_major_formatter(charts.percent)
    top.set_title("The two rates")
    top.legend(loc="upper left", bbox_to_anchor=(0.205, 0.9), frameon=False, fontsize=9)
    off = d[d["weth_borrow_apr"] > 0.10]
    if len(off):
        pk = off["weth_borrow_apr"].idxmax()
        top.annotate(f"Off scale: WETH rate peaked at {off['weth_borrow_apr'].max() * 100:.0f}% on {pk:%d %b %Y}",
                     xy=(0.215, 0.955), xycoords="axes fraction", va="top", fontsize=8.5, color=charts.INK2)
    sp30 = d["spread"].rolling(30, min_periods=20).mean()
    bot.fill_between(d.index, d["spread"].clip(-0.06, 0.04), 0, color=charts.GRID, linewidth=0, label="Daily")
    bot.plot(d.index, sp30, color=charts.INK, linewidth=1.3, label="30-day average")
    bot.axhline(0, color=charts.INK2, linewidth=0.9)
    bot.set_ylim(-0.06, 0.04)
    bot.yaxis.set_major_formatter(charts.percent)
    bot.set_title("Spread: stETH yield minus WETH borrow rate (clipped to −6% … +4%)")
    bot.legend(loc="lower left", frameon=False, fontsize=9, ncols=2)
    for i, r in enumerate(cap.itertuples(), start=1):
        for ax in axes:
            ax.axvline(r.date, color=charts.INK2, linewidth=0.9, linestyle=(0, (3, 3)))
        top.annotate(str(i), xy=(r.date, 1.0), xycoords=("data", "axes fraction"), xytext=(-6, 3),
                     textcoords="offset points", ha="right", va="bottom", fontsize=8.5, color=charts.INK2, fontweight="bold")
    bot.xaxis.set_major_locator(mdates.YearLocator())
    bot.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    for ax in axes:
        ax.margins(x=0.005)
    charts._title(fig, "Borrow-and-stake on Aave Ethereum: stETH yield vs. the WETH borrow rate",
                  f"Annual rates. WETH from the v2 Core market until {pd.Timestamp(H5_V3_FROM):%d %b %Y}, v3 Core after. "
                  "Above zero, borrowing ETH to stake it paid before costs.")
    key = "Capacity dates:  " + "    ".join(f"{i}  {r.date:%d %b %Y}" for i, r in enumerate(cap.itertuples(), start=1))
    fig.subplots_adjust(left=0.065, right=0.985, top=0.85, bottom=0.115, hspace=0.28)
    charts._finish(fig, "h5_spread_steth_weth.png", key,
                   "Sources: DefiLlama yields (Lido stETH); Aave v2/v3 Ethereum subgraphs via the pool panel; rate curves read on-chain.")


def _pct(x, d=2):
    return f"{x * 100:.{d}f}%"


def report(sp: pd.DataFrame, cap: pd.DataFrame, log_rows: list):
    yr = sp.dropna(subset=["spread"]).groupby(sp["date"].dt.year)["spread"]
    yearly = pd.DataFrame({"days": yr.size(), "mean": yr.mean(), "median": yr.median(),
                           "share_positive": yr.apply(lambda s: (s > 0).mean())})
    labels = ["Early v3, spread open", "rsETH exploit, pool drained", "Latest Sunday in the panel"]
    lines = [
        "# H5 borrow-and-stake: worked example", "",
        "Built by `make h5` (also part of `make fetch` and `make build`). Numbers come from "
        "`data/processed/h5_spread.csv` and `data/processed/h5_capacity.csv`.", "",
        "## Definitions", "",
        "- **Spread** = stETH staking yield − WETH variable borrow rate, both annual (APR). "
        "The stETH yield is Lido's figure from DefiLlama, taken as the median of the trailing 7 days because single days spike to 10–15%. "
        f"The WETH rate is the daily average from the pool panel: Ethereum v2 Core until {pd.Timestamp(H5_V3_FROM):%d %b %Y}, v3 Core after.",
        "- **Break-even utilization U\\*** = the utilization at which the WETH borrow rate, on the rate curve in force "
        "that day, equals the stETH yield.",
        "- **Capacity ΔB** = (U\\* − U) × pool base = borrowed WETH × (U\\* / U − 1), with deposits held fixed. "
        "It is the extra WETH that could be borrowed before the spread closes. "
        "A negative ΔB is the WETH that would have to be repaid to reopen it.",
        "- **U** is Aave's own definition, debt ÷ (debt + cash in the pool). From v3.1 the cash is the pool's virtual "
        "balance, read on-chain at the same block as the 00:00 UTC snapshot.", "",
        "The rate curve (kink, base rate, slope 1, slope 2) is read from the Aave contracts at each date's block. "
        "The Graph's v3 subgraph still reports the curve from before the 2024 rate-contract upgrade "
        "(90% kink, 80% slope 2 for WETH), which does not reproduce the rates the pool actually charged.", "",
        "This is a gross spread. It leaves out gas, the stETH/ETH price risk, liquidation risk and the "
        "collateral side of the trade.", "",
        "## Capacity on three dates", "",
        "| | " + " | ".join(f"{i}. {r.date:%d %b %Y}" for i, r in enumerate(cap.itertuples(), start=1)) + " |",
        "|---|" + "---|" * len(cap),
        "| What the date shows | " + " | ".join(labels[:len(cap)]) + " |",
        "| stETH yield (7-day median) | " + " | ".join(_pct(r.steth_yield_7d) for r in cap.itertuples()) + " |",
        "| WETH borrow rate | " + " | ".join(_pct(r.pool_rate_now) for r in cap.itertuples()) + " |",
        "| Spread | " + " | ".join(_pct(r.spread_now) for r in cap.itertuples()) + " |",
        "| Rate curve: kink / base / slope 1 / slope 2 | " + " | ".join(
            f"{r.u_opt * 100:.0f}% / {r.base * 100:.1f}% / {r.slope1 * 100:.2f}% / {r.slope2 * 100:.0f}%" for r in cap.itertuples()) + " |",
        "| Rate the curve gives at U (check) | " + " | ".join(_pct(r.curve_rate_now) for r in cap.itertuples()) + " |",
        "| WETH borrowed | " + " | ".join(f"{r.borrowed_weth:,.0f}" for r in cap.itertuples()) + " |",
        "| Utilization U | " + " | ".join(_pct(r.utilization, 1) for r in cap.itertuples()) + " |",
        "| Break-even utilization U\\* | " + " | ".join(_pct(r.breakeven_utilization, 1) for r in cap.itertuples()) + " |",
        "| **Capacity ΔB, WETH** | " + " | ".join(f"**{r.delta_b_weth:+,.0f}**" for r in cap.itertuples()) + " |",
        "| ΔB, USD | " + " | ".join(f"${r.delta_b_usd / 1e6:+,.0f}M" for r in cap.itertuples()) + " |",
        "| ΔB as a share of WETH borrowed | " + " | ".join(f"{r.delta_b_vs_borrowed * 100:+.0f}%" for r in cap.itertuples()) + " |",
        "",
        "## Spread by year", "",
        "| Year | Days | Mean | Median | Days above zero |", "|---|---|---|---|---|",
    ]
    lines += [f"| {y} | {r["days"]:.0f} | {_pct(r["mean"])} | {_pct(r["median"])} | {r["share_positive"] * 100:.0f}% |" for y, r in yearly.iterrows()]
    lines += ["", "![Spread chart](charts/h5_spread_steth_weth.png)", ""]
    if log_rows:
        lines += ["## Data quality", "", "| Series | Issue | Action |", "|---|---|---|"]
        lines += [f"| {s} | {i} | {a} |" for _, s, i, a in log_rows]
        lines.append("")
    (REPORTS / "h5_borrow_and_stake.md").write_text("\n".join(lines))


def build(panel: pd.DataFrame, log: GapLog):
    n0 = len(log.rows)
    y = h5.steth_yield(json.loads((RAW / "defillama" / "yields_lido_steth.json").read_text())["payload"], log)
    sp = h5.spread(panel, y, log)
    cap = h5.capacity(panel, y, _states())
    sp.to_csv(PROCESSED / "h5_spread.csv", index=False, float_format="%.10g")
    cap.to_csv(PROCESSED / "h5_capacity.csv", index=False, float_format="%.10g")
    chart(sp, cap)
    report(sp, cap, log.rows[n0:])
    return sp, cap


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="refetch the H5 inputs, ignoring the raw cache")
    args = ap.parse_args()
    fetch(args.refresh)
    sp, cap = build(pd.read_parquet(PROCESSED / "pool_panel.parquet"), GapLog())
    print(cap[["date", "spread_now", "utilization", "breakeven_utilization", "delta_b_weth", "delta_b_usd"]].to_string(index=False))
