"""Checks on the full pool panel. Run `make build` first."""
import pandas as pd
import pytest

from aave_pipeline.config import PROCESSED

KEY = ["date", "chain", "version", "market", "asset"]
# Stated tolerance for the panel's v3 borrowed total against DefiLlama on the comparison date.
V3_BORROWED_TOLERANCE = 0.10


@pytest.fixture(scope="module")
def panel():
    return pd.read_parquet(PROCESSED / "pool_panel.parquet")


@pytest.fixture(scope="module")
def chain_daily():
    return pd.read_parquet(PROCESSED / "chain_daily.parquet")


def test_no_duplicate_keys(panel):
    assert not panel.duplicated(KEY).any()


def test_utilization_equals_borrowed_over_supplied(panel):
    d = panel.dropna(subset=["utilization", "supplied_qty", "borrowed_qty"])
    d = d[d["supplied_qty"] > 0]
    assert ((d["borrowed_qty"] / d["supplied_qty"] - d["utilization"]).abs() < 1e-9).all()
    # In USD the identity is exact only where one price converts both sides (subgraph markets).
    u = d[d["size_source"] == "thegraph"].dropna(subset=["supplied_usd", "borrowed_usd"])
    u = u[u["supplied_usd"] > 0]
    assert ((u["borrowed_usd"] / u["supplied_usd"] - u["utilization"]).abs() < 1e-6).all()


def test_pool_sums_match_chain_totals(panel, chain_daily):
    sums = panel.groupby(["date", "chain"])[["supplied_usd", "borrowed_usd", "est_revenue_usd"]].sum(min_count=1)
    c = chain_daily.set_index(["date", "chain"]).loc[sums.index]
    for col in sums:
        diff = (sums[col] - c[col]).abs().fillna(0)
        assert (diff <= 1e-6 * sums[col].abs().fillna(0) + 1e-3).all(), col


def test_v3_borrowed_within_tolerance_of_defillama():
    gap = pd.read_csv(PROCESSED / "panel_vs_defillama.csv").set_index("version")
    assert abs(gap.loc["v3", "borrowed_gap"]) < V3_BORROWED_TOLERANCE, gap.to_string()


def test_dates_are_midnight_utc(panel):
    assert (panel["date"] == panel["date"].dt.normalize()).all()


def test_estimate_matches_its_formula(panel):
    d = panel.dropna(subset=["est_revenue_usd"])
    expect = d["borrowed_usd"] * d["borrow_apr"] / 365 * d["reserve_factor"]
    assert ((d["est_revenue_usd"] - expect).abs() <= 1e-9 * expect.abs() + 1e-9).all()


def test_rates_are_plausible(panel):
    r = panel["borrow_apr"].dropna()
    assert (r > -0.001).all()
    assert r.quantile(0.999) < 5  # under 500% a year
