"""Per-reserve daily panel: supplied, borrowed, utilization, rates, estimated revenue."""
import json

import numpy as np
import pandas as pd

from ..config import AAVE_API_MARKETS, DAY, LLAMA_SYMBOL, PHASE2_POOLS, RAW, SUBGRAPHS
from .common import GapLog, is_cutoff, load_raw, to_date

RAY = 1e27
COLS = ["date", "chain", "version", "market", "asset_group", "asset", "supplied_usd", "borrowed_usd",
        "supplied_qty", "borrowed_qty", "utilization", "supply_apr", "borrow_apr", "supply_apy",
        "borrow_apy", "reserve_factor", "est_revenue_usd", "price_usd", "price_source", "state_age_hours",
        "size_source", "rate_source"]


def current_reserve_factors() -> dict:
    """(chain, token address) -> current reserve factor, from the Aave v3 API (main market per chain)."""
    payload, _ = load_raw("aave_api", "v3_markets")
    out = {}
    for m in payload["data"]["markets"]:
        if any(x in m["name"] for x in ("EtherFi", "Lido", "Horizon")):
            continue
        for r in m["reserves"]:
            if r["borrowInfo"]:
                out[(m["chain"]["name"], r["underlyingToken"]["address"].lower())] = float(r["borrowInfo"]["reserveFactor"]["value"])
    return out


def _llama_implied_price(chain: str, symbol: str) -> pd.Series:
    """Daily price implied by DefiLlama aave-v3 figures: USD value / token quantity."""
    llama, _ = load_raw("defillama", "protocol_aave-v3")
    out = {}
    for key in (chain, f"{chain}-borrowed"):
        v = llama["chainTvls"].get(key)
        if not v:
            continue
        qty = {p["date"]: p["tokens"].get(symbol) for p in v["tokens"]}
        for p in v["tokensInUsd"]:
            usd, q = p["tokens"].get(symbol), qty.get(p["date"])
            if is_cutoff(p["date"]) and usd and q and usd > 0 and q > 0:
                out.setdefault(to_date(p["date"]), usd / q)
    return pd.Series(out, dtype=float)


def _from_subgraph(chain, version, market, group, token, log: GapLog) -> pd.DataFrame:
    tag = f"{chain}_{version}_{market}".lower()
    info, _ = load_raw("thegraph", f"{tag}_{token}_info")
    info = info["data"]["reserves"][0]
    dec = int(info["decimals"])
    rows = []
    for f in sorted((RAW / "thegraph").glob(f"{tag}_{token}_[0-9]*_[0-9]*.json")):
        data = json.loads(f.read_text())["payload"]["data"]
        for k, items in data.items():
            if items:
                it, ts = items[0], int(k[1:])
                rows.append(dict(
                    date=to_date(ts),
                    # totalATokenSupply is what suppliers are owed (deposits plus accrued interest).
                    supplied_qty=int(it["totalATokenSupply"]) / 10 ** dec,
                    borrowed_qty=(int(it["totalCurrentVariableDebt"]) + int(it["totalPrincipalStableDebt"])) / 10 ** dec,
                    supply_apr=int(it["liquidityRate"]) / RAY,
                    borrow_apr=int(it["variableBorrowRate"]) / RAY,
                    price_usd=int(it["priceInUsd"]) / 1e8,
                    state_age_hours=(ts - int(it["timestamp"])) / 3600))
    df = pd.DataFrame(rows).drop_duplicates("date").sort_values("date")
    df["asset"] = info["symbol"]
    df["supplied_usd"] = df["supplied_qty"] * df["price_usd"]
    df["borrowed_usd"] = df["borrowed_qty"] * df["price_usd"]
    df["utilization"] = np.where(df["supplied_qty"] > 0, df["borrowed_qty"] / df["supplied_qty"], np.nan)
    df["size_source"] = df["rate_source"] = "thegraph"
    name = f"{chain} {market} {info['symbol']}"
    log.missing_days("The Graph", name, df["date"])
    stale = int((df["state_age_hours"] > 24).sum())
    if stale:
        log.add("The Graph", name, f"{stale} day(s) where the last on-chain update was more than 24h before the cutoff "
                f"(max {df['state_age_hours'].max():.0f}h)", "Kept. Rates are exact; amounts exclude interest accrued since that update")
    df["price_source"] = "aave_oracle_via_thegraph"
    bad = df["price_usd"] <= 0
    if bad.any():
        # Some subgraphs report a zero oracle price. Fall back to the price implied
        # by DefiLlama's USD and quantity figures for the same chain, symbol and day.
        implied = _llama_implied_price(chain, info["symbol"].upper())
        df.loc[bad, "price_usd"] = df.loc[bad, "date"].map(implied)
        df.loc[bad, "price_source"] = "defillama_implied"
        still = int(df["price_usd"].isna().sum())
        log.add("The Graph", name, f"{int(bad.sum())} day(s) with a zero oracle price",
                f"Price taken from DefiLlama (USD / quantity) instead; {still} day(s) had no DefiLlama price and USD amounts are missing")
        df["supplied_usd"] = df["supplied_qty"] * df["price_usd"]
        df["borrowed_usd"] = df["borrowed_qty"] * df["price_usd"]
    return df


def _from_api_and_llama(chain, version, market, group, token, rf, log: GapLog) -> pd.DataFrame:
    """Chains with no subgraph: rates from the Aave API (last 365 days), borrowed from DefiLlama.

    Supplied is DERIVED: the pool pays suppliers what borrowers pay minus the
    reserve factor, so utilization = supply_apr / (borrow_apr * (1 - rf)) and
    supplied = borrowed / utilization. Uses today's reserve factor throughout.
    """
    chain_id, _pool = AAVE_API_MARKETS[(chain, version, market)]
    rates = {}
    for kind in ["borrow", "supply"]:
        payload, pulled = load_raw("aave_api", f"v3_{kind}_apy_{chain_id}_{token}")
        s = pd.Series({pd.Timestamp(x["date"][:10]): float(x["avgRate"]["value"]) for x in payload["data"][f"{kind}APYHistory"]})
        rates[kind] = s[s.index < pd.Timestamp(pulled[:10])]  # drop the incomplete current day
    df = pd.DataFrame({"borrow_apy": rates["borrow"], "supply_apy": rates["supply"]})
    # The API reports the average APY over UTC day D. We assign it to the cutoff
    # that ends that day (D+1 00:00), the first moment it is fully observable.
    df.index = df.index + pd.Timedelta(days=1)
    df["borrow_apr"] = np.log1p(df["borrow_apy"])
    df["supply_apr"] = np.log1p(df["supply_apy"])

    sym = LLAMA_SYMBOL[(chain, group)]
    llama, _ = load_raw("defillama", "protocol_aave-v3")
    b = llama["chainTvls"][f"{chain}-borrowed"]
    usd = pd.Series({to_date(p["date"]): p["tokens"].get(sym) for p in b["tokensInUsd"] if is_cutoff(p["date"])})
    qty = pd.Series({to_date(p["date"]): p["tokens"].get(sym) for p in b["tokens"] if is_cutoff(p["date"])})
    df = df.join(pd.DataFrame({"borrowed_usd": usd, "borrowed_qty": qty}), how="outer").sort_index()
    df = df[df["borrowed_usd"].notna() | df["borrow_apy"].notna()]

    util = df["supply_apr"] / (df["borrow_apr"] * (1 - rf))
    df["utilization"] = util.where((util > 0) & (util <= 1.02)).clip(upper=1.0)
    df["supplied_usd"] = df["borrowed_usd"] / df["utilization"]
    df["supplied_qty"] = df["borrowed_qty"] / df["utilization"]
    df["price_usd"] = df["borrowed_usd"] / df["borrowed_qty"]
    df["state_age_hours"] = np.nan
    df["price_source"] = "defillama_implied"
    df["asset"] = sym
    df["size_source"] = "defillama_borrowed+derived_supplied"
    df["rate_source"] = "aave_api_daily_avg"
    df = df.rename_axis("date").reset_index()
    name = f"{chain} {market} {sym}"
    log.missing_days("DefiLlama + Aave API", name, df["date"])
    n_no_rate = int(df["borrow_apy"].isna().sum())
    if n_no_rate:
        log.add("Aave v3 API", name, f"{n_no_rate} day(s) with borrowed but no rate (before the API's 365-day window)",
                "Rates, utilization, supplied and estimated revenue left missing")
    n_bad = int((df["borrow_apy"].notna() & df["utilization"].isna()).sum())
    if n_bad:
        log.add("Derived", name, f"{n_bad} day(s) where derived utilization fell outside (0, 1.02]", "Utilization and supplied left missing")
    log.add("DefiLlama protocol/aave-v3", name, "Per-token TVL is unusable on Plasma (USDT0 is negative), so supplied cannot be read directly",
            "Supplied derived from rates and today's reserve factor; labeled in size_source")
    return df


def build(log: GapLog) -> pd.DataFrame:
    rfs = current_reserve_factors()
    frames = []
    for chain, version, market, group, token in PHASE2_POOLS:
        rf = rfs.get((chain, token))
        if (chain, version, market) in SUBGRAPHS:
            df = _from_subgraph(chain, version, market, group, token, log)
        else:
            df = _from_api_and_llama(chain, version, market, group, token, rf, log)
        df["chain"], df["version"], df["market"], df["asset_group"] = chain, version, market, group
        df["supply_apy"] = np.expm1(df["supply_apr"])
        df["borrow_apy"] = np.expm1(df["borrow_apr"])
        # Today's reserve factor applied to every date (no history in Phase 2).
        df["reserve_factor"] = rf
        # Estimate only: one day of borrow interest times the protocol's share.
        df["est_revenue_usd"] = df["borrowed_usd"] * df["borrow_apr"] / 365 * rf
        frames.append(df[COLS])
    panel = pd.concat(frames, ignore_index=True).sort_values(["date", "chain", "market", "asset"])
    return panel.reset_index(drop=True)
