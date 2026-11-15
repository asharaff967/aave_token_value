"""Daily AAVE, BTC, ETH prices at 00:00 UTC."""
import json

import pandas as pd

from ..config import RAW
from .common import GapLog, to_date


def _coinbase(pair: str) -> pd.Series:
    rows = []
    for f in sorted((RAW / "coinbase").glob(f"{pair}_*.json")):
        rows.extend(json.loads(f.read_text())["payload"])
    df = pd.DataFrame(rows, columns=["time", "low", "high", "open", "close", "volume"]).drop_duplicates("time")
    # The candle for day D opens at D 00:00 UTC, so its open is the price at our cutoff.
    return pd.Series(df["open"].values, index=pd.DatetimeIndex(to_date(df["time"])), name=pair).sort_index()


def build(log: GapLog) -> pd.DataFrame:
    px = pd.concat([_coinbase("AAVE-USD"), _coinbase("BTC-USD"), _coinbase("ETH-USD")], axis=1)
    px.columns = ["aave_usd", "btc_usd", "eth_usd"]
    px["aave_source"] = px["aave_usd"].notna().map({True: "coinbase_open", False: None})

    # Backfill AAVE before its Coinbase listing from DefiLlama (stamped within ~36 min of 00:00).
    pts = []
    for f in sorted((RAW / "defillama").glob("coins_coingecko_aave_*.json")):
        pts.extend(json.loads(f.read_text())["payload"].get("coins", {}).get("coingecko:aave", {}).get("prices", []))
    if pts:
        ll = pd.DataFrame(pts)
        ll["date"] = to_date(ll["timestamp"]).dt.round("D")
        ll = ll.drop_duplicates("date").set_index("date")["price"]
        fill = px["aave_usd"].isna() & px.index.isin(ll.index)
        px.loc[fill, "aave_usd"] = ll.reindex(px.index)[fill]
        px.loc[fill, "aave_source"] = "defillama_coins"

    for c in ["aave_usd", "btc_usd", "eth_usd"]:
        log.missing_days("Coinbase / DefiLlama coins", c, px.index[px[c].notna()])
    px.index.name = "date"
    return px.reset_index()
