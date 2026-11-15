"""Coinbase Exchange public daily candles. No key needed. Max 300 per call."""
from ..config import DAY
from ..http import cached_request


def daily_candles(pair: str, start_ts: int, end_ts: int, refresh: bool = False) -> list[list]:
    """Rows of [time, low, high, open, close, volume]; time is the 00:00 UTC open.

    Windows are fixed 300-day blocks from start_ts so completed blocks stay
    cached. The final (current) block is refetched only with refresh.
    """
    from datetime import datetime, timezone
    iso = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out, ts = [], start_ts
    while ts <= end_ts:
        block_end = min(ts + 299 * DAY, end_ts)
        rows = cached_request("coinbase", f"{pair}_{ts}_{block_end}",
                              f"https://api.exchange.coinbase.com/products/{pair}/candles",
                              params={"granularity": DAY, "start": iso(ts), "end": iso(block_end)},
                              refresh=refresh, min_interval=0.4)
        out.extend(rows)
        ts = block_end + DAY
    return out
