"""Helpers shared by transforms. Transforms only read data/raw; no network."""
import json

import pandas as pd

from ..config import DAY, RAW


def load_raw(source: str, name: str):
    """Return (payload, pulled_at_utc) for a cached raw response."""
    d = json.loads((RAW / source / f"{name}.json").read_text())
    return d["payload"], d["pulled_at_utc"]


def to_date(ts) -> pd.Timestamp:
    r = pd.to_datetime(ts, unit="s", utc=True)
    return r.dt.tz_localize(None) if isinstance(r, pd.Series) else r.tz_localize(None)


def is_cutoff(ts: int) -> bool:
    """True if a unix timestamp is exactly 00:00:00 UTC."""
    return ts % DAY == 0


class GapLog:
    """Collects data-quality findings for reports/data_quality.md."""

    def __init__(self):
        self.rows = []

    def add(self, source, series, issue, action):
        self.rows.append((source, series, issue, action))

    def missing_days(self, source, series, dates, action="Left missing"):
        """Log calendar days absent between the first and last date of a series."""
        dates = pd.DatetimeIndex(sorted(set(dates)))
        if len(dates) < 2:
            return
        missing = pd.date_range(dates[0], dates[-1], freq="D").difference(dates)
        if len(missing):
            shown = ", ".join(d.strftime("%Y-%m-%d") for d in missing[:6])
            more = f" and {len(missing) - 6} more" if len(missing) > 6 else ""
            self.add(source, series, f"{len(missing)} missing day(s): {shown}{more}", action)
