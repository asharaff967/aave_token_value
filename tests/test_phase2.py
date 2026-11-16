"""Checks on the processed Phase 2 outputs. Run `make build` first."""
import pandas as pd
import pytest

from aave_pipeline.config import PROCESSED, REFERENCE


@pytest.fixture(scope="module")
def pools():
    return pd.read_csv(PROCESSED / "pools_phase2_daily.csv", parse_dates=["date"])


@pytest.fixture(scope="module")
def chains():
    return pd.read_csv(PROCESSED / "protocol_chain_daily.csv", parse_dates=["date"])


def test_pool_keys_unique(pools):
    assert not pools.duplicated(["date", "chain", "version", "market", "asset"]).any()


def test_chain_keys_unique(chains):
    assert not chains.duplicated(["date", "chain"]).any()


def test_utilization_is_borrowed_over_supplied(pools):
    d = pools[pools["size_source"] == "thegraph"].dropna(subset=["utilization", "supplied_usd", "borrowed_usd"])
    d = d[d["supplied_usd"] > 0]
    assert ((d["borrowed_usd"] / d["supplied_usd"] - d["utilization"]).abs() < 1e-6).all()


def test_utilization_in_range(pools):
    u = pools["utilization"].dropna()
    assert (u >= 0).all() and (u <= 1.01).all()


def test_supplied_is_tvl_plus_borrowed(chains):
    d = chains.dropna(subset=["tvl_usd", "borrowed_usd"])
    assert ((d["tvl_usd"] + d["borrowed_usd"] - d["supplied_usd"]).abs() < 1).all()


def test_all_dates_are_midnight(pools, chains):
    for df in (pools, chains):
        assert (df["date"] == df["date"].dt.normalize()).all()


def test_matches_14_nov_snapshot(chains):
    t = chains[chains["date"] == "2026-11-14"][["tvl_usd", "borrowed_usd"]].sum()
    assert abs(t["tvl_usd"] / 15.53e9 - 1) < 0.01
    assert abs(t["borrowed_usd"] / 11.59e9 - 1) < 0.01


def test_events_have_sources():
    ev = pd.read_csv(REFERENCE / "events.csv", parse_dates=["date"])
    assert list(ev.columns) == ["date", "event", "source"]
    assert ev["source"].str.len().gt(20).all()
