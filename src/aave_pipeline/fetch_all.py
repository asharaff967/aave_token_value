"""Fetch every raw input. Cached responses are reused unless --refresh is passed.

    make fetch            (or: PYTHONPATH=src python -m aave_pipeline.fetch_all [--refresh])
"""
import argparse
import calendar
import time

from .config import (ALL_SUBGRAPHS, API_ONLY_MARKETS, DAY, LLAMA_BLOCK_CHAIN, LLAMA_FEE_SLUGS, LLAMA_VERSION_SLUGS,
                     SUBGRAPH_START, V4_CHAIN_IDS)
from . import h5
from .fetch import aave_api, blocks, coinbase, defillama, thegraph


def tag_of(chain, version, market):
    return f"{chain}_{version}_{market}".lower().replace(" ", "").replace("(", "").replace(")", "")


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

    print("Per chain: block number at each daily cutoff (DefiLlama), then every reserve at each cutoff (The Graph)")
    starts = {k: int(calendar.timegm(time.strptime(v, "%Y-%m-%d"))) for k, v in SUBGRAPH_START.items()}
    for chain, key in LLAMA_BLOCK_CHAIN.items():
        first = min(ts for (c, _, _), ts in starts.items() if c == chain)
        found = blocks.daily_blocks(chain, key, list(range(first, today + DAY, DAY)), refresh)
        chain_blocks = {ts: d["height"] for ts, d in found.items()}
        print(f"  {chain}: blocks for {len(found):,} of {(today - first) // DAY + 1:,} days")
        for (c, version, market), sub_id in ALL_SUBGRAPHS.items():
            if c != chain:
                continue
            wanted = {ts: b for ts, b in chain_blocks.items() if ts >= starts[(c, version, market)]}
            try:
                n = thegraph.reserves_at_cutoffs(sub_id, tag_of(c, version, market), wanted, refresh)
                print(f"  {chain} {version} {market}: {n:,} of {len(wanted):,} days cached")
            except RuntimeError as e:
                print(f"  FAILED {chain} {version} {market}: {str(e)[:200]}")
        # Address-based daily prices for tokens the subgraph cannot price.
        need: dict[str, int] = {}
        for (c, version, market) in ALL_SUBGRAPHS:
            if c == chain:
                for addr, ts in thegraph.reserves_needing_prices(tag_of(c, version, market), version).items():
                    need[addr] = min(need.get(addr, ts), ts)
        got = sum(1 for addr, ts in need.items() if defillama.coin_chart(f"{key}:{addr}", ts - DAY, today + DAY, refresh))
        print(f"  {chain}: DefiLlama prices found for {got} of {len(need)} tokens without a usable oracle price")
    h5.fetch(refresh)
    print("Done.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="refetch everything, ignoring the raw cache")
    main(ap.parse_args().refresh)
