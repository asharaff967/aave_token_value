"""Weekly panel, H2/H3 regressions, H4 walk-forward forecasts and robustness.

    make models           (or: PYTHONPATH=src python -m aave_pipeline.forecast [--refresh])

Reads data/processed/ (run `make build` first on a fresh clone) plus three small
external series, downloaded once and cached in data/raw/: the 3-month T-bill
(FRED DTB3) and total and GHO stablecoin supply (DefiLlama). Writes
data/processed/weekly_panel.*, the forecast_*.csv results and reports/forecasting.md.
"""
import argparse

import pandas as pd

from ..config import PROCESSED
from ..fetch import defillama, fred
from . import models, report, weekly


def fetch(refresh: bool = False):
    fred.series("DTB3", refresh)
    defillama.stablecoin_chart("all", None, refresh)
    defillama.stablecoin_chart("gho", "118", refresh)


def main(refresh: bool = False):
    fetch(refresh)
    w = weekly.build()
    weekly.save(w)
    print(f"weekly_panel: {len(w)} weeks, {w['date'].min():%Y-%m-%d} to {w['date'].max():%Y-%m-%d}")

    preds, picks = models.walk_forward(w)
    scores = models.score_table(preds)
    comps = models.comparisons(preds)
    reg = models.regimes(preds, w)
    hist, h3 = models.historical(w)
    robust = models.robustness(w)
    chains = pd.read_csv(PROCESSED / "protocol_chain_daily.csv", parse_dates=["date"])
    prices = pd.read_parquet(PROCESSED / "daily_prices.parquet")
    daily = models.daily_revenue_check(chains, prices)
    nxt = models.next_week(w)
    report.write(w, preds, picks, scores, comps, reg, hist, h3, robust, daily, nxt, prices)
    print(scores[["R2_oos", "RMSE", "hit_rate"]].to_string(float_format=lambda v: f"{v:.4f}"))
    print("wrote reports/forecasting.md")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="download the external series again")
    main(ap.parse_args().refresh)
