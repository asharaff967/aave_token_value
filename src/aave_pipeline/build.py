"""Rebuild every processed file, chart and report from cached raw data. No network.

    python -m aave_pipeline.build
"""
from datetime import datetime, timezone

import pandas as pd

from . import charts, report
from .config import PROCESSED, REFERENCE, REPORTS
from .transform import pools, prices, protocol
from .transform.common import GapLog


def write_quality(log: GapLog):
    lines = ["# Data quality log", "",
             f"Rebuilt {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC by `python -m aave_pipeline.build`. "
             "Nothing is forward filled or interpolated. Every gap found is listed here.", "",
             "| Source | Series | Issue | Action |", "|---|---|---|---|"]
    lines += [f"| {s} | {n} | {i} | {a} |" for s, n, i, a in log.rows] or ["| | | No gaps found | |"]
    (REPORTS / "data_quality.md").write_text("\n".join(lines) + "\n")


def main():
    PROCESSED.mkdir(parents=True, exist_ok=True)
    log = GapLog()

    by_version, by_chain = protocol.build(log)
    px = prices.build(log)
    panel = pools.build(log)
    events = pd.read_csv(REFERENCE / "events.csv", parse_dates=["date"])

    by_version.to_csv(PROCESSED / "protocol_chain_version_daily.csv", index=False)
    by_chain.to_csv(PROCESSED / "protocol_chain_daily.csv", index=False)
    px.to_csv(PROCESSED / "daily_prices.csv", index=False)
    panel.to_csv(PROCESSED / "pools_phase2_daily.csv", index=False)

    indexed = charts.make_all(by_chain, panel, px, events)
    report.meeting_summary(by_version, by_chain, panel, px, events, indexed, log)
    write_quality(log)
    print(f"protocol_chain_daily: {len(by_chain):,} rows, {by_chain['date'].min():%Y-%m-%d} to {by_chain['date'].max():%Y-%m-%d}")
    print(f"pools_phase2_daily:   {len(panel):,} rows, {panel['date'].min():%Y-%m-%d} to {panel['date'].max():%Y-%m-%d}")
    print(f"daily_prices:         {len(px):,} rows, {px['date'].min():%Y-%m-%d} to {px['date'].max():%Y-%m-%d}")
    print(f"data quality findings: {len(log.rows)}")


if __name__ == "__main__":
    main()
