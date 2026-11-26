"""Rebuild every processed file, chart and report from cached raw data. No network.

    make build            (or: PYTHONPATH=src python -m aave_pipeline.build)
"""
from datetime import datetime, timezone

import pandas as pd

from . import charts, h5, report
from .config import PROCESSED, REFERENCE, REPORTS
from .transform import pools, prices, protocol
from .transform.common import GapLog


def write_quality(log: GapLog):
    df = pd.DataFrame(log.rows, columns=["Source", "Series", "Issue", "Action"])
    lines = ["# Data quality log", "",
             f"Rebuilt {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC by `make build`. "
             "Nothing is forward filled or interpolated. Every gap the pipeline found is listed here "
             f"({len(df)} findings).", ""]
    for src, g in df.groupby("Source", sort=False):
        lines += [f"## {src}", "", "| Series | Issue | Action |", "|---|---|---|"]
        lines += [f"| {r.Series} | {r.Issue} | {r.Action} |" for r in g.itertuples()]
        lines.append("")
    (REPORTS / "data_quality.md").write_text("\n".join(lines))


def save(df: pd.DataFrame, name: str, csv: bool = True):
    df.to_parquet(PROCESSED / f"{name}.parquet", index=False)
    if csv:
        df.to_csv(PROCESSED / f"{name}.csv", index=False, float_format="%.10g")


def defillama_gap(panel, by_version, date):
    """Panel totals vs DefiLlama on one date, by version."""
    p = panel[panel["date"] == date].groupby("version")[["supplied_usd", "borrowed_usd"]].sum()
    ll = by_version[by_version["date"] == date].copy()
    ll["version"] = ll["version"].replace({"v3-horizon": "v3"})
    ll = ll.groupby("version")[["supplied_usd", "borrowed_usd"]].sum()
    g = p.join(ll.add_suffix("_l"), how="left").add_suffix("").reset_index()
    g.columns = [c if c.endswith("_l") or c == "version" else c + "_p" for c in g.columns]
    out = pd.DataFrame({"date": date, "version": g["version"],
                        "panel_supplied": g["supplied_usd_p"], "defillama_supplied": g["supplied_usd_l"],
                        "supplied_gap": g["supplied_usd_p"] / g["supplied_usd_l"] - 1,
                        "panel_borrowed": g["borrowed_usd_p"], "defillama_borrowed": g["borrowed_usd_l"],
                        "borrowed_gap": g["borrowed_usd_p"] / g["borrowed_usd_l"] - 1})
    return out


def main():
    PROCESSED.mkdir(parents=True, exist_ok=True)
    log = GapLog()

    by_version, by_chain = protocol.build(log)
    px = prices.build(log)
    panel = pools.build(log)
    chain_panel = pools.chain_daily(panel, by_chain)
    phase2 = pools.phase2_subset(panel)
    events = pd.read_csv(REFERENCE / "events.csv", parse_dates=["date"])

    save(panel, "pool_panel")
    save(chain_panel, "chain_daily")
    save(px, "daily_prices")
    by_version.to_csv(PROCESSED / "protocol_chain_version_daily.csv", index=False)
    by_chain.to_csv(PROCESSED / "protocol_chain_daily.csv", index=False)
    phase2.to_csv(PROCESSED / "pools_phase2_daily.csv", index=False, float_format="%.10g")
    groups = panel.groupby(["asset", "asset_group"]).agg(chains=("chain", "nunique"), versions=("version", lambda x: ", ".join(sorted(set(x))))).reset_index()
    groups.to_csv(REFERENCE / "asset_groups.csv", index=False)

    # Phase 2 meeting outputs
    chart_data = charts.make_all(by_chain, phase2, px, events)
    report.meeting_summary(by_version, by_chain, phase2, px, events, chart_data, log)

    # Phase 3 overview
    end = panel.loc[panel["est_revenue_usd"].notna(), "date"].max()
    start = end - pd.Timedelta(days=364)
    rank365 = report.pool_ranking(panel, start, end)
    rank30 = report.pool_ranking(panel, end - pd.Timedelta(days=29), end)
    rank365.to_csv(PROCESSED / "pool_revenue_ranking.csv", index=False, float_format="%.10g")
    # Latest date on which every version is present in both the panel and DefiLlama.
    common = set(by_version.loc[by_version["borrowed_usd"].notna(), "date"])
    for v in panel["version"].unique():
        common &= set(panel.loc[panel["version"] == v, "date"])
    gap_date = max(common)
    gap = defillama_gap(panel, by_version, gap_date)
    gap.to_csv(PROCESSED / "panel_vs_defillama.csv", index=False)
    shares = charts.make_overview(panel, chain_panel, events, rank365, start, end)
    report.overview(panel, chain_panel, by_version, shares, rank365, rank30, gap, start, end)

    h5.build(panel, log)  # H5 borrow-and-stake worked example

    write_quality(log)
    print(f"pool_panel:   {len(panel):,} rows, {panel.groupby(['chain', 'version', 'market', 'asset']).ngroups} pools, "
          f"{panel['date'].min():%Y-%m-%d} to {panel['date'].max():%Y-%m-%d}")
    print(f"chain_daily:  {len(chain_panel):,} rows")
    print(f"daily_prices: {len(px):,} rows, {px['date'].min():%Y-%m-%d} to {px['date'].max():%Y-%m-%d}")
    print(f"data quality findings: {len(log.rows)}")


if __name__ == "__main__":
    main()
