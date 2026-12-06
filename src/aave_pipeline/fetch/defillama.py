"""DefiLlama: protocol TVL/borrowed, fees/revenue, coin prices. No key needed."""
from ..config import DAY
from ..http import cached_request

SRC = "defillama"


def protocol(slug: str, refresh: bool = False):
    return cached_request(SRC, f"protocol_{slug}", f"https://api.llama.fi/protocol/{slug}",
                          refresh=refresh, min_interval=1.0)


def fees(slug: str, data_type: str, refresh: bool = False):
    return cached_request(SRC, f"fees_{slug}_{data_type}", f"https://api.llama.fi/summary/fees/{slug}",
                          params={"dataType": data_type}, refresh=refresh, min_interval=1.0)


def coin_chart(coin: str, start_ts: int, end_ts: int, refresh: bool = False) -> list[dict]:
    """Daily prices for one coin between two timestamps.

    The API returns at most 500 points per call and pages can come back
    short, so each page starts from the last timestamp actually received.
    """
    out, ts = [], start_ts
    while ts < end_ts:
        page = cached_request(SRC, f"coins_{coin.replace(':', '_')}_{ts}",
                              f"https://coins.llama.fi/chart/{coin}",
                              params={"start": ts, "span": 500, "period": "1d"},
                              refresh=refresh, min_interval=1.0)
        prices = page.get("coins", {}).get(coin, {}).get("prices", [])
        prices = [p for p in prices if p["timestamp"] < end_ts]
        if not prices:
            break
        out.extend(prices)
        ts = prices[-1]["timestamp"] + DAY // 2
    return out


def yield_chart(pool: str, name: str, refresh: bool = False):
    """Daily yield history for one DefiLlama yields pool (for example Lido stETH)."""
    return cached_request(SRC, f"yields_{name}", f"https://yields.llama.fi/chart/{pool}",
                          refresh=refresh, min_interval=1.0)


def stablecoin_chart(name: str, stablecoin_id: str | None = None, refresh: bool = False):
    """Daily circulating supply: all stablecoins, or one (GHO is id 118). Dates are unix 00:00 UTC."""
    params = {"stablecoin": stablecoin_id} if stablecoin_id else None
    return cached_request(SRC, f"stablecoins_{name}", "https://stablecoins.llama.fi/stablecoincharts/all",
                          params=params, refresh=refresh, min_interval=1.0)
