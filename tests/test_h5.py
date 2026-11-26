"""H5 borrow-and-stake: rate-curve maths, and the built outputs. Run `make h5` or `make build` first."""
import pandas as pd
import pytest

from aave_pipeline.config import H5_DATES, PROCESSED
from aave_pipeline.transform.h5 import borrow_rate, breakeven_utilization

CURVE = {"u_opt": 0.92, "base": 0.0, "slope1": 0.022, "slope2": 0.06}


@pytest.mark.parametrize("y", [0.005, 0.02, 0.022, 0.03, 0.07])
def test_breakeven_inverts_the_curve(y):
    u = breakeven_utilization(y, CURVE)
    assert borrow_rate(u, CURVE) == pytest.approx(y)


def test_breakeven_bounds():
    assert breakeven_utilization(0.0, CURVE) == 0.0  # a pool at any utilization charges at least the base rate
    assert breakeven_utilization(0.50, CURVE) == 1.0  # above the maximum rate: only cash in the pool limits it


@pytest.fixture(scope="module")
def capacity():
    return pd.read_csv(PROCESSED / "h5_capacity.csv", parse_dates=["date"])


def test_capacity_dates(capacity):
    assert list(capacity["date"].dt.strftime("%Y-%m-%d")) == H5_DATES


def test_curve_reproduces_the_pool_rate(capacity):
    """The on-chain curve at the measured utilization must give the rate the pool actually charged."""
    assert ((capacity["curve_rate_now"] - capacity["pool_rate_now"]).abs() < 5e-4).all()


def test_capacity_sign_matches_spread(capacity):
    assert ((capacity["delta_b_weth"] > 0) == (capacity["spread_now"] > 0)).all()


def test_spread_is_not_filled():
    sp = pd.read_csv(PROCESSED / "h5_spread.csv", parse_dates=["date"])
    assert not sp["date"].duplicated().any()
    assert (sp["spread"] - (sp["steth_yield_7d"] - sp["weth_borrow_apr"])).abs().max() < 1e-9  # CSV keeps 10 significant digits
