"""Fetch every raw input. Cached responses are reused unless --refresh is passed.

    make fetch            (or: PYTHONPATH=src python -m aave_pipeline.fetch_all [--refresh])
"""
import argparse
import time
from concurrent.futures import ThreadPoolExecutor

from .config import (ALL_SUBGRAPHS, API_ONLY_MARKETS, DAY, LLAMA_FEE_SLUGS, LLAMA_VERSION_SLUGS, V4_CHAIN_IDS)
from .fetch import aave_api, coinbase, defillama, thegraph


def tag_of(chain, version, market):
    return f"{chain}_{version}_{market}".lower().replace(" ", "").replace("(", "").replace(")", "")


def _pull_reserve(args):
    sub_id, tag, r, today, refresh = args
    if not r["paramsHistory"]:
        return 0
    start = (int(r["paramsHistory"][0]["timestamp"]) // DAY + 1) * DAY
    return len(thegraph.reserve_daily_state(sub_id, tag, r["id"], r["underlyingAsset"], start, today, refresh))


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

    print("Aave v3 API: current reserves, and APY history for markets without a subgraph")
    markets = aave_api.v3_markets(refresh)["data"]["markets"]
    for m in markets:
        if m["name"] in API_ONLY_MARKETS:
            for r in m["reserves"]:
                for kind in ["borrow", "supply"]:
                    aave_api.v3_apy_history(kind, m["chain"]["chainId"], m["address"], r["underlyingToken"]["address"],
                                            refresh, market_name=m["name"])
            print(f"  {m['name']}: {len(m['reserves'])} reserves")

    print("Aave v4 API: hub assets and history")
    hubs = aave_api.v4_hub_assets(V4_CHAIN_IDS, refresh)["data"]["hubAssets"]
    for a in hubs:
        aave_api.v4_hub_asset_history(a["id"], refresh)
    print(f"  {len(hubs)} hub assets")

    print("The Graph: daily state of every reserve")
    for (chain, version, market), sub_id in ALL_SUBGRAPHS.items():
        tag = tag_of(chain, version, market)
        reserves = thegraph.list_reserves(sub_id, tag, refresh)
        with ThreadPoolExecutor(4) as ex:
            n = sum(ex.map(_pull_reserve, [(sub_id, tag, r, today, refresh) for r in reserves]))
        print(f"  {chain} {version} {market}: {len(reserves)} reserves, {n:,} reserve-days")
    print("Done.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="refetch everything, ignoring the raw cache")
    main(ap.parse_args().refresh)
