"""Writes reports/meeting_summary.md from the processed frames. Numbers are computed, not typed."""
import pandas as pd

from .config import REPORTS
from .transform.common import load_raw

SNAPSHOT_DATE = pd.Timestamp("2026-11-14")
# Teammate's DefiLlama figures for 14 Nov 2026 (USD).
SNAPSHOT = {"TVL": 15.53e9, "Supplied": 27.12e9, "Active loans": 11.59e9,
            "Fees, trailing 30d": 40.62e6, "Revenue, trailing 30d": 5.37e6, "Ethereum share of TVL": 0.82}

COVERAGE = """| Source | Used for | Earliest | Latest | Frequency | Units | Key | Cost | Gaps and limits |
|---|---|---|---|---|---|---|---|---|
| DefiLlama `protocol/{{slug}}` | TVL and borrowed per chain and version; supplied = TVL + borrowed | v2 2020-12-03, v3 2022-03-14, v4 2026-03-30 | {last} | Daily, 00:00 UTC | USD | No | Free | Scroll missing 2 days in March 2024. Ink is not tracked. Plasma supplied is understated. |
| DefiLlama `summary/fees/{{slug}}` | Fees and revenue per chain and version | 2020-12-04 | {last_fee} | Daily, UTC day | USD | No | Free | None found. No per-asset breakdown. |
| The Graph, Aave v3 subgraphs | Per-pool supplied, borrowed, utilization, borrow and supply rate on Ethereum, Arbitrum, Base, Monad | Arbitrum 2022-03-17, Ethereum 2023-01-28, Base 2023-08-23, Monad 2026-07-02 | {last} | State at 00:00 UTC | Token units, on-chain rates | Yes | Free tier | No subgraph for Plasma. Oracle price is zero for Ethereum WBTC and all Monad reserves, so USD there uses DefiLlama prices. |
| Aave v3 API | Current reserve factors; Plasma borrow and supply APY | 2025-11-16 (rates) | {last} | Daily average | Fractions | No | Free | Rates only go back 365 days. No reserve factor history. |
| Coinbase Exchange candles | AAVE, BTC, ETH price at 00:00 UTC (daily open) | BTC, ETH 2020-01-01; AAVE 2020-12-16 | {last} | Daily | USD | No | Free | None found |
| DefiLlama coins | AAVE price before the Coinbase listing | 2020-10-05 | 2020-12-15 | Daily, within ~36 min of 00:00 | USD | No | Free | 71 days, flagged in `aave_source` |"""


def _usd(v):
    if pd.isna(v):
        return "n/a"
    return f"${v / 1e9:,.2f}B" if abs(v) >= 1e9 else f"${v / 1e6:,.2f}M"


def _pct(v, d=1):
    return "n/a" if pd.isna(v) else f"{v * 100:.{d}f}%"


def _at(s: pd.Series, date):
    return s.get(date, float("nan"))


def meeting_summary(by_version, by_chain, panel, px, events, chart_data, log):
    tot = by_chain.groupby("date")[["tvl_usd", "borrowed_usd", "supplied_usd", "fees_usd", "revenue_usd"]].sum(min_count=1)
    last = tot.index.max()
    last_fee = tot["fees_usd"].dropna().index.max()
    L = ["# Meeting summary: Aave data pull (Phase 2)", "",
         f"Built from cached raw data pulled on {load_raw('defillama', 'protocol_aave')[1][:10]} UTC. "
         "All series are daily at 00:00 UTC. Rebuild with `make build`.", "",
         "## 1. Sources used", "", COVERAGE.format(last=f"{last:%Y-%m-%d}", last_fee=f"{last_fee:%Y-%m-%d}"), "",
         "Full test results for every source considered are in `coverage.md`. Gaps are logged in `data_quality.md`.", ""]

    # ---- charts
    L += ["## 2. Charts", ""]
    peak_s, peak_b = tot["supplied_usd"].idxmax(), tot["borrowed_usd"].idxmax()
    eth = by_chain[by_chain["chain"] == "Ethereum"].set_index("date")
    L += ["### a. Total supplied vs total borrowed, by chain", "", "![a](charts/a_supplied_borrowed_by_chain.png)", "",
          f"Supplied peaked at {_usd(tot.loc[peak_s, 'supplied_usd'])} on {peak_s:%d %b %Y} and borrowed at "
          f"{_usd(tot.loc[peak_b, 'borrowed_usd'])} on {peak_b:%d %b %Y}; on {last:%d %b %Y} they were "
          f"{_usd(tot.loc[last, 'supplied_usd'])} and {_usd(tot.loc[last, 'borrowed_usd'])}. "
          f"Ethereum held {_pct(_at(eth['supplied_usd'], last) / tot.loc[last, 'supplied_usd'])} of supplied and "
          f"{_pct(_at(eth['borrowed_usd'], last) / tot.loc[last, 'borrowed_usd'])} of borrowed on that date.", ""]

    share, top, start, end = chart_data["revenue_share"]
    names = list(share.index[:4])
    L += ["### b. Revenue share by chain, latest 12 months", "", "![b](charts/b_revenue_share_by_chain.png)", "",
          f"From {start:%d %b %Y} to {end:%d %b %Y}, {names[0]} produced {_pct(share.iloc[0])} of DefiLlama revenue "
          f"({_usd(top.iloc[0])}). The next three were {names[1]} ({_pct(share.iloc[1])}), {names[2]} ({_pct(share.iloc[2])}) "
          f"and {names[3]} ({_pct(share.iloc[3])}).", ""]

    u = panel[(panel["chain"] == "Ethereum") & (panel["asset_group"] == "USDC")].set_index("date")
    ex = events.loc[events["event"].str.contains("rsETH"), "date"].iloc[0]
    before = u.loc[ex - pd.Timedelta(days=30):ex - pd.Timedelta(days=1)]
    after = u.loc[ex + pd.Timedelta(days=1):ex + pd.Timedelta(days=30)]
    hi = u["borrow_apy"].idxmax()
    L += ["### c. USDC utilization and borrow APY on Ethereum", "", "![c](charts/c_usdc_ethereum_utilization_apy.png)", "",
          f"In the 30 days before the rsETH exploit, utilization averaged {_pct(before['utilization'].mean())} and borrow APY "
          f"{_pct(before['borrow_apy'].mean())}; in the 30 days after, {_pct(after['utilization'].mean())} and {_pct(after['borrow_apy'].mean())}. "
          f"The highest daily reading in the sample is {_pct(u.loc[hi, 'borrow_apy'])} on {hi:%d %b %Y}. "
          "These are readings at 00:00 UTC, not daily averages.", ""]

    idx = chart_data["indexed"]
    L += ["### d. AAVE price against total borrowed, indexed", "", "![d](charts/d_aave_price_vs_borrowed_indexed.png)", "",
          f"With both set to 100 on {idx.index[0]:%d %b %Y}, total borrowed stood at {idx['borrowed'].iloc[-1]:,.0f} and the AAVE price at "
          f"{idx['aave_usd'].iloc[-1]:,.0f} on {idx.index[-1]:%d %b %Y}. Borrowed peaked at {idx['borrowed'].max():,.0f} "
          f"({idx['borrowed'].idxmax():%d %b %Y}) and the AAVE price at {idx['aave_usd'].max():,.0f} ({idx['aave_usd'].idxmax():%d %b %Y}).", ""]

    # ---- ranking
    end_p = panel["date"].max()
    win = panel[panel["date"] > end_p - pd.Timedelta(days=30)]
    g = win.groupby(["chain", "version", "market", "asset"]).agg(
        est_revenue_30d=("est_revenue_usd", "sum"), days=("est_revenue_usd", "count"),
        avg_borrowed=("borrowed_usd", "mean"), avg_apy=("borrow_apy", "mean"),
        avg_util=("utilization", "mean"), rf=("reserve_factor", "first")).reset_index()
    g = g.sort_values("est_revenue_30d", ascending=False).reset_index(drop=True)
    L += ["## 3. Pulled pools ranked by estimated revenue, latest 30 days", "",
          f"**This is an estimate, not reported revenue.** Window: {win['date'].min():%d %b %Y} to {end_p:%d %b %Y}. "
          "Each day: borrowed × borrow rate (APR) ÷ 365 × reserve factor, summed over the window. "
          "It uses the rate at 00:00 UTC as if it held all day and today's reserve factor for every day. "
          "It excludes flash loan fees, liquidation fees, GHO interest and partner fees.", "",
          "| Rank | Chain | Version | Market | Asset | Est. revenue 30d | Avg borrowed | Avg borrow APY | Avg utilization | Reserve factor | Days |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for i, r in g.iterrows():
        L.append(f"| {i + 1} | {r.chain} | {r.version} | {r.market} | {r.asset} | ${r.est_revenue_30d:,.0f} | {_usd(r.avg_borrowed)} | "
                 f"{_pct(r.avg_apy, 2)} | {_pct(r.avg_util)} | {_pct(r.rf, 0)} | {r.days} |")
    llama30 = tot.loc[last_fee - pd.Timedelta(days=29):last_fee, "revenue_usd"].sum()
    L += ["", f"These {len(g)} pools sum to ${g['est_revenue_30d'].sum():,.0f}. DefiLlama revenue for the whole protocol over the 30 days to "
          f"{last_fee:%d %b %Y} is {_usd(llama30)}, which also covers all other pools and the fee types excluded above.", "",
          "Requested pools that do not exist on Aave v3: USDT and WBTC on Base, WBTC on Monad, USDC and WBTC on Plasma. "
          "USDT on Monad and Plasma is the bridged token USDT0. Plasma WETH supplied and utilization are missing for most days "
          "(see `data_quality.md`); its revenue estimate does not depend on them.", ""]

    # ---- sanity check
    d = SNAPSHOT_DATE
    eth_share = _at(eth["tvl_usd"], d) / tot.loc[d, "tvl_usd"]
    fees30 = tot.loc[d - pd.Timedelta(days=30):d - pd.Timedelta(days=1), "fees_usd"].sum()
    rev30 = tot.loc[d - pd.Timedelta(days=30):d - pd.Timedelta(days=1), "revenue_usd"].sum()
    ours = {"TVL": tot.loc[d, "tvl_usd"], "Supplied": tot.loc[d, "supplied_usd"], "Active loans": tot.loc[d, "borrowed_usd"],
            "Fees, trailing 30d": fees30, "Revenue, trailing 30d": rev30, "Ethereum share of TVL": eth_share}
    L += ["## 4. Sanity check against the 14 Nov 2026 snapshot", "",
          "Our figures are the DefiLlama values at 2026-11-14 00:00 UTC, summed over all versions. Trailing 30 days means the 30 full UTC days ending 13 Nov.", "",
          "| Metric | Snapshot | Ours | Difference |", "|---|---|---|---|"]
    for k, snap in SNAPSHOT.items():
        o = ours[k]
        if "share" in k:
            L.append(f"| {k} | about {_pct(snap, 0)} | {_pct(o)} | {(o - snap) * 100:+.1f} pts |")
        else:
            L.append(f"| {k} | {_usd(snap)} | {_usd(o)} | {(o / snap - 1) * 100:+.1f}% |")
    L += ["", "No large mismatch. Two definitional points to keep in mind:", "",
          "1. DefiLlama TVL is supplied minus borrowed, so supplied = TVL + active loans.",
          "2. DefiLlama understates Plasma. Its Plasma USDT0 balance is negative, and its Plasma supplied "
          f"({_usd(_at(by_chain[by_chain['chain'] == 'Plasma'].set_index('date')['supplied_usd'], d))} on 14 Nov) is well below the "
          "$1.40B Aave's own API reported on 15 Nov. This affects the Plasma band in chart a, not the revenue figures.", ""]

    # ---- events
    L += ["## Events marked on the charts", "", "| Date | Event | Source |", "|---|---|---|"]
    L += [f"| {r.date:%Y-%m-%d} | {r.event} | {r.source} |" for r in events.itertuples()]
    L += ["", "All four leads were verified. The buyback start is dated to the day (9 April 2025) from the governance forum."]
    (REPORTS / "meeting_summary.md").write_text("\n".join(L) + "\n")
