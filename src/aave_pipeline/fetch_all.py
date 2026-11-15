"""Fetch every raw input. Cached responses are reused unless --refresh is passed.

    python -m aave_pipeline.fetch_all [--refresh]
"""
import argparse
import time

from .config import (AAVE_API_MARKETS, DAY, LLAMA_FEE_SLUGS, LLAMA_VERSION_SLUGS, PHASE2_POOLS, SUBGRAPHS)
from .fetch import aave_api, coinbase, defillama, thegraph


def main(refresh: bool = False):
    today = int(time.time()) // DAY * DAY

    print("DefiLlama protocol TVL and borrowed")
    for slug in ["aave"] + LLAMA_VERSION_SLUGS:
        defillama.protocol(slug, refresh)

    print("DefiLlama fees and revenue")
    for slug in LLAMA_FEE_SLUGS:
        for dt in ["dailyFees", "dailyRevenue", "dailySupplySideRevenue", "dailyHoldersRevenue"]:
            defillama.fees(slug, dt, refresh)

    print("Prices")
    for pair in ["AAVE-USD", "BTC-USD", "ETH-USD"]:
        coinbase.daily_candles(pair, 1577836800, today, refresh)  # from 2020-01-01
    defillama.coin_chart("coingecko:aave", 1601510400, 1608076800, refresh)  # 2020-10-01 to 2020-12-16

    print("Aave v3 API: current reserves")
    aave_api.v3_markets(refresh)

    print("Pool history")
    for chain, version, market, group, token in PHASE2_POOLS:
        key = (chain, version, market)
        tag = f"{chain}_{version}_{market}".lower()
        if key in SUBGRAPHS:
            info = thegraph.reserve_info(SUBGRAPHS[key], tag, token, refresh)
            first = int(info["paramsHistory"][0]["timestamp"])
            start = (first // DAY + 1) * DAY
            thegraph.reserve_daily_state(SUBGRAPHS[key], tag, info["id"], token, start, today, refresh)
        else:
            chain_id, pool = AAVE_API_MARKETS[key]
            for kind in ["borrow", "supply"]:
                aave_api.v3_apy_history(kind, chain_id, pool, token, refresh)
        print(f"  {chain} {market} {group}")
    print("Done.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="refetch everything, ignoring the raw cache")
    main(ap.parse_args().refresh)
