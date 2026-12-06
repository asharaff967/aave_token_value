"""Weekly panel and forecasting: no look-ahead, correct folds, and sane test statistics.

The panel tests need data/processed/ (run `make build`) and the cached external
series (`make models` downloads them once).
"""
import numpy as np
import pandas as pd
import pytest

from aave_pipeline.config import PROCESSED
from aave_pipeline.forecast import models, stats, weekly

ORIGIN = pd.Timestamp("2025-06-15")  # any Sunday inside the sample


@pytest.fixture(scope="module")
def inputs():
    return {"panel": pd.read_parquet(PROCESSED / "pool_panel.parquet"),
            "prices": pd.read_parquet(PROCESSED / "daily_prices.parquet"),
            "chains": pd.read_csv(PROCESSED / "protocol_chain_daily.csv", parse_dates=["date"]),
            "spread": pd.read_csv(PROCESSED / "h5_spread.csv", parse_dates=["date"]),
            "tbill": weekly.tbill_daily(), "stables": weekly.stablecoin_daily("all"), "gho": weekly.stablecoin_daily("gho")}


@pytest.fixture(scope="module")
def w(inputs):
    return weekly.build(**inputs)


def feature_cols():
    return weekly.MARKET + weekly.FUNDAMENTALS + weekly.SIZE


def test_rows_are_sundays_and_target_is_next_return(w):
    assert (w["date"].dt.day_of_week == 6).all()
    assert (w["date"].diff().dropna() == pd.Timedelta(weeks=1)).all()
    pd.testing.assert_series_equal(w["target"].iloc[:-1].reset_index(drop=True),
                                   w["r_aave"].iloc[1:].reset_index(drop=True), check_names=False)


def test_no_missing_features(w):
    assert w[feature_cols()].notna().all().all()


def _features_at(w, d):
    return w.loc[w["date"] == d, feature_cols()].iloc[0]


def test_flows_dated_on_the_cutoff_are_not_used(inputs, w):
    """Revenue, rates and spreads dated the cutoff day itself cover the day after it, so they must not move week t's features."""
    chains, panel, spread = inputs["chains"].copy(), inputs["panel"].copy(), inputs["spread"].copy()
    chains.loc[chains["date"] >= ORIGIN, "revenue_usd"] *= 50
    panel.loc[panel["date"] >= ORIGIN, ["borrow_apr", "supply_apy"]] += 0.5
    spread.loc[spread["date"] >= ORIGIN, "spread"] += 0.5
    w2 = weekly.build(**{**inputs, "chains": chains, "panel": panel, "spread": spread})
    pd.testing.assert_series_equal(_features_at(w, ORIGIN), _features_at(w2, ORIGIN))


def test_later_data_does_not_move_features(inputs, w):
    """Changing every input after the cutoff leaves week t's features unchanged (only the target may change)."""
    after = ORIGIN + pd.Timedelta(days=1)
    alt = {k: v.copy() for k, v in inputs.items()}
    for k in ["panel", "prices", "chains", "spread"]:
        num = alt[k].select_dtypes("number").columns
        alt[k].loc[alt[k]["date"] >= after, num] *= 1.7
    for k in ["tbill", "stables", "gho"]:
        alt[k][alt[k].index >= after] *= 1.7
    w2 = weekly.build(**alt)
    pd.testing.assert_series_equal(_features_at(w, ORIGIN), _features_at(w2, ORIGIN))
    assert w.loc[w["date"] == ORIGIN, "target"].iloc[0] != w2.loc[w2["date"] == ORIGIN, "target"].iloc[0]


@pytest.mark.parametrize("h", [1, 4])
def test_folds_train_only_on_realized_targets(w, h):
    d = models.with_horizon(w, h)
    seen = set()
    for q, tr, te in models.folds(d, h=h):
        origin = d.loc[te, "date"].min()
        # the latest training target is realized no later than the first forecast origin
        assert d.loc[tr, "date"].max() + pd.Timedelta(weeks=h) <= origin
        assert not seen & set(te)
        seen |= set(te)
    assert d.loc[sorted(seen), "quarter"].min() == models.FIRST_TEST_QUARTER


def test_model_inputs_are_not_collinear(w):
    """No forecast or same-week feature set has a near-identity (e.g. loans, deposits and utilization together)."""
    d = w.dropna(subset=["target"])
    for cols in [*models.MODELS.values(), ["r_eth", "r_btc", *models.H3_BLOCK]]:
        assert stats.vif(d[cols]).max() < 10


def test_r2_oos():
    y = np.array([1.0, -1.0, 2.0])
    assert stats.r2_oos(y, y, np.zeros(3)) == 1.0
    assert stats.r2_oos(y, np.zeros(3), np.zeros(3)) == 0.0


def test_dm_and_cw_detect_a_better_model():
    rng = np.random.default_rng(0)
    x = rng.normal(size=600)
    y = 0.5 * x + rng.normal(size=600)
    small, big = np.zeros(600), 0.5 * x
    assert stats.diebold_mariano(y - small, y - big)["p_one_sided"] < 0.01
    assert stats.clark_west(y, small, big)["p_one_sided"] < 0.01
    # and not when the extra variable is noise
    noise = 0.3 * rng.normal(size=600)
    assert stats.clark_west(rng.normal(size=600), small, noise)["p_one_sided"] > 0.05


def test_pesaran_timmermann():
    rng = np.random.default_rng(1)
    y = rng.normal(size=400)
    assert stats.pesaran_timmermann(y, y + 0.1 * rng.normal(size=400))["p_one_sided"] < 0.01
    assert stats.pesaran_timmermann(y, rng.normal(size=400))["hit_rate"] == pytest.approx(0.5, abs=0.08)


def test_quantity_growth_ignores_new_pools():
    """A pool that appears in week t counts neither as growth nor in utilization for that week."""
    base = dict(chain="X", version="v3", market="Core", price_usd=1.0)
    rows = [dict(date="2025-01-05", asset="A", supplied_qty=100, borrowed_qty=50, **base),
            dict(date="2025-01-12", asset="A", supplied_qty=110, borrowed_qty=55, **base),
            dict(date="2025-01-12", asset="NEW", supplied_qty=1e6, borrowed_qty=1e6, **base)]
    p = pd.DataFrame(rows).assign(date=lambda d: pd.to_datetime(d["date"]))
    g = weekly.quantity_growth(p, pd.DatetimeIndex(["2025-01-05", "2025-01-12"]))
    assert g["loan_g"].iloc[0] == pytest.approx(np.log(1.1))
    assert g["d_util"].iloc[0] == pytest.approx(0.0)
