"""Per-reserve daily panel for every Aave reserve: sizes, rates, estimated revenue.

Date conventions (all UTC):
  * Stocks dated D (supplied, borrowed, utilization, price, *_spot rates) are the
    state at D 00:00.
  * Average rates and flows dated D (borrow_apr, supply_apr, the APYs,
    est_revenue_usd, rf_accrued_usd) cover the UTC day that starts at D 00:00.
    They become observable at D+1 00:00, so the latest date has stocks only.
"""
import json
import re

import numpy as np
import pandas as pd

from ..config import ALL_SUBGRAPHS, API_ONLY_MARKETS, DAY, LLAMA_BLOCK_CHAIN, PHASE2_POOLS, RAW
from ..fetch_all import tag_of
from .common import GapLog, is_cutoff, load_raw, to_date
from .protocol import norm_chain

RAY = 1e27
REBASING = {"AMPL", "STETH"}
V2_AMM_PROVIDER = "0xacc030ef66f9dfeae9cbb0cd1b25654b82cfa8d5"
COLS = ["date", "chain", "version", "market", "asset", "asset_group", "token_address",
        "supplied_usd", "borrowed_usd", "supplied_qty", "borrowed_qty", "utilization",
        "supply_apy", "borrow_apy", "supply_apr", "borrow_apr", "borrow_apr_spot", "supply_apr_spot",
        "reserve_factor", "est_revenue_usd", "rf_accrued_usd", "price_usd",
        "state_age_hours", "size_source", "rate_source", "price_source"]

_STABLE = re.compile(r"USD|DAI|GHO|EUR|FRAX|MAI$|MIMATIC|GBP|BRL|JPY|CHF|FEI|RAI$|UST$|USTB|USCC|JTRSY|JAAA|VBILL|"
                     r"MGLOBAL|MWIN|BUIDL|SGD|AUD|MXN|KRW|COP|ZAR|PHP|NGN|KES|GHS|XOF")
_NOT_ETH = {"ETHFI"}


def norm_symbol(sym: str) -> str:
    return sym.upper().replace("₮", "T")


def asset_group(sym: str) -> str:
    """Coarse grouping by symbol: stables, ETH, BTC, other. Listed in data/reference/asset_groups.csv."""
    s = norm_symbol(sym)
    if "BTC" in s:
        return "BTC"
    if "ETH" in s and s not in _NOT_ETH:
        return "ETH"
    if _STABLE.search(s):
        return "stables"
    return "other"


# ---------------------------------------------------------------- DefiLlama token tables

_LLAMA_CACHE: dict = {}


def llama_tokens(slug: str) -> dict:
    """{(chain, symbol): DataFrame[date -> tvl_usd, tvl_qty, borrowed_usd, borrowed_qty]} for one slug."""
    if slug in _LLAMA_CACHE:
        return _LLAMA_CACHE[slug]
    payload, _ = load_raw("defillama", f"protocol_{slug}")
    rows = []
    for key, v in payload["chainTvls"].items():
        if key in ("staking", "pool2", "borrowed") or key.endswith(("-staking", "-pool2")):
            continue
        chain, kind = (key[:-9], "borrowed") if key.endswith("-borrowed") else (key, "tvl")
        for field, unit in (("tokensInUsd", "usd"), ("tokens", "qty")):
            for p in v.get(field) or []:
                if is_cutoff(p["date"]):
                    for sym, val in p["tokens"].items():
                        rows.append((p["date"], norm_chain(chain), sym, f"{kind}_{unit}", val))
    df = pd.DataFrame(rows, columns=["ts", "chain", "symbol", "col", "value"])
    df["date"] = to_date(df["ts"])
    out = {}
    for (chain, sym), g in df.groupby(["chain", "symbol"]):
        w = g.pivot_table(index="date", columns="col", values="value", aggfunc="first")
        for c in ("tvl_usd", "tvl_qty", "borrowed_usd", "borrowed_qty"):
            if c not in w:
                w[c] = np.nan
        out[(chain, sym)] = w
    _LLAMA_CACHE[slug] = out
    return out


def llama_implied_price(slug: str, chain: str, symbol: str) -> pd.Series:
    """Daily price implied by DefiLlama: USD value / token quantity."""
    w = llama_tokens(slug).get((chain, norm_symbol(symbol)))
    if w is None:
        return pd.Series(dtype=float)
    p = (w["tvl_usd"] / w["tvl_qty"]).where(w["tvl_qty"] > 0)
    p2 = (w["borrowed_usd"] / w["borrowed_qty"]).where(w["borrowed_qty"] > 0)
    p = p.fillna(p2)  # two readings of the same day's price, not a fill through time
    return p[(p > 0) & np.isfinite(p)]


def llama_address_price(chain: str, token: str) -> pd.Series:
    """Daily price from DefiLlama's coins API by token address (stamped within ~40 min of 00:00)."""
    key = LLAMA_BLOCK_CHAIN.get(chain)
    pts = []
    for f in (RAW / "defillama").glob(f"coins_{key}_{token}_*.json"):
        for v in json.loads(f.read_text())["payload"].get("coins", {}).values():
            pts.extend(v.get("prices", []))
    if not pts:
        return pd.Series(dtype=float)
    d = pd.DataFrame(pts)
    d["date"] = to_date(d["timestamp"]).dt.round("D")
    d = d[(to_date(d["timestamp"]) - d["date"]).abs() <= pd.Timedelta(hours=2)]
    return d.drop_duplicates("date").set_index("date")["price"]


# ---------------------------------------------------------------- subgraph reserves


def _load_states(tag: str) -> pd.DataFrame:
    """Every cached (cutoff, reserve) snapshot for one subgraph as a raw frame."""
    rows = []
    for f in sorted((RAW / "thegraph" / tag).glob("state_*.json")):
        for k, reserves in json.loads(f.read_text())["payload"]["data"].items():
            ts = int(k[1:])
            for r in reserves or []:
                dec = int(r["decimals"])
                rows.append((ts, r["id"], r["symbol"], r["underlyingAsset"].lower(), int(r["lastUpdateTimestamp"]),
                             int(r["totalATokenSupply"]) / 10 ** dec,
                             (int(r["totalCurrentVariableDebt"]) + int(r["totalPrincipalStableDebt"])) / 10 ** dec,
                             int(r["liquidityRate"]) / RAY, int(r["variableBorrowRate"]) / RAY,
                             int(r["variableBorrowIndex"]) / RAY, int(r["liquidityIndex"]) / RAY,
                             int(r["lifetimeReserveFactorAccrued"]) / 10 ** dec,
                             int(r["reserveFactor"]) / 1e4, int((r.get("price") or {}).get("priceInEth") or 0)))
    return pd.DataFrame(rows, columns=["ts", "rid", "asset", "token_address", "upd", "supplied_qty", "borrowed_qty",
                                       "supply_apr_spot", "borrow_apr_spot", "vb_index", "liq_index", "rf_lifetime",
                                       "reserve_factor", "price_raw"])


def _subgraph_reserve(chain, version, market, df: pd.DataFrame, log: GapLog) -> pd.DataFrame:
    df = df.drop_duplicates("ts").sort_values("ts").copy()
    symbol = df["asset"].iloc[-1]
    name = f"{chain} {version} {market} {symbol}"
    df["asset"] = symbol  # a few tokens were renamed on-chain; use the latest symbol throughout
    df["date"] = to_date(df["ts"])
    df["state_age_hours"] = np.where(df["upd"] > 0, (df["ts"] - df["upd"]) / 3600, np.nan)
    name = f"{chain} {version} {market} {symbol}"

    # Average rate over the day starting at D: growth of the interest index from D to D+1.
    # The stored index only moves when someone touches the reserve, so first carry it to the
    # cutoff at the rate in force (which is constant between updates). Without this, a quiet
    # reserve shows weeks of interest landing on one day. Borrow interest compounds; supply is linear.
    age_years = (df["ts"] - df["upd"]).where(df["upd"] > 0, 0) / (365 * DAY)
    vb = df["vb_index"] * np.exp(df["borrow_apr_spot"] * age_years)
    liq = df["liq_index"] * (1 + df["supply_apr_spot"] * age_years)
    one_day = df["date"].shift(-1) - df["date"] == pd.Timedelta(days=1)
    ok = one_day & (vb > 0) & (liq > 0)
    with np.errstate(divide="ignore", invalid="ignore"):
        df["borrow_apr"] = np.where(ok, np.log(vb.shift(-1) / vb) * 365, np.nan)
        df["supply_apr"] = np.where(ok, (liq.shift(-1) / liq - 1) * 365, np.nan)
    df["rf_accrued_qty"] = np.where(one_day, df["rf_lifetime"].shift(-1) - df["rf_lifetime"], np.nan)
    if (df["rf_lifetime"] == 0).all() and (df["borrowed_qty"] > 0).any():
        df["rf_accrued_qty"] = np.nan  # this subgraph never records treasury accrual

    # Recorded balances can be negative for rebasing tokens (stETH on v2). Treat as missing.
    neg = (df["supplied_qty"] < 0) | (df["borrowed_qty"] < 0)
    if neg.any():
        log.add("The Graph", name, f"{int(neg.sum())} day(s) with a negative recorded balance", "Supplied and borrowed set to missing on those days")
        df.loc[neg, ["supplied_qty", "borrowed_qty"]] = np.nan

    # Rebasing tokens change everyone's balance without a transaction, so the recorded supply
    # and the interest indexes do not describe them.
    if symbol.upper() in REBASING:
        log.add("The Graph", name, "Rebasing token: recorded supply and interest indexes are not meaningful",
                "Supplied, utilization and average rates set to missing; borrowed and spot rates kept")
        df["supplied_qty"] = np.nan
        df[["borrow_apr", "supply_apr"]] = np.nan

    # Average rates that are negative or above 1,000% a year are index artefacts (dust-sized or
    # abandoned reserves, v2 AMM pool tokens).
    wild = (df["borrow_apr"] > 10) | (df["borrow_apr"] < -0.001) | (df["supply_apr"] < -0.001)
    if wild.any():
        log.add("The Graph", name, f"{int(wild.sum())} day(s) with an average rate below zero or above 1,000% a year",
                "Average rates set to missing on those days; spot rates kept")
        df.loc[wild, ["borrow_apr", "supply_apr"]] = np.nan

    # Price, in order of preference:
    #   1. DefiLlama price by token address (fetched for tokens the oracle cannot price)
    #   2. DefiLlama USD value / quantity for the same chain, symbol and day
    #   3. The Aave oracle price stored in the subgraph (v3 only: USD, 8 decimals)
    # The stored oracle price is last because it is only refreshed on some events and was found
    # stale (WETH at $1,782 on 2024-06-01). v2 oracles quote in ETH and are not used.
    token = df["token_address"].iloc[-1]
    slug = "aave-v3" if version == "v3" else "aave-v2"
    oracle = pd.Series(np.where(df["price_raw"] > 0, df["price_raw"] / 1e8, np.nan), index=df["date"]) if version == "v3" else pd.Series(dtype=float)
    df["price_usd"], df["price_source"] = np.nan, None
    for label, series in (("defillama_coins_by_address", llama_address_price(chain, token)),
                          ("defillama_implied", llama_implied_price(slug, chain, symbol)),
                          ("aave_oracle_via_thegraph", oracle)):
        miss = df["price_usd"].isna()
        df.loc[miss, "price_usd"] = df.loc[miss, "date"].map(series)
        df.loc[miss & df["price_usd"].notna(), "price_source"] = label
    active = (df["supplied_qty"] > 0) & df["price_usd"].isna()
    if active.any():
        log.add("Prices", name, f"{int(active.sum())} of {len(df)} day(s) with a balance but no price from DefiLlama or the oracle",
                "USD amounts missing on those days; quantities and rates kept")

    df["supplied_usd"] = df["supplied_qty"] * df["price_usd"]
    df["borrowed_usd"] = df["borrowed_qty"] * df["price_usd"]
    df["utilization"] = np.where(df["supplied_qty"] > 0, df["borrowed_qty"] / df["supplied_qty"], np.nan)
    df["rf_accrued_usd"] = df["rf_accrued_qty"] * df["price_usd"]
    df["size_source"] = "thegraph"
    df["rate_source"] = np.where(df["borrow_apr"].notna(), "thegraph_index_daily_avg", None)
    log.missing_days("The Graph", name, df["date"])
    return df


def subgraph_frames(log: GapLog) -> list[pd.DataFrame]:
    frames = []
    for (chain, version, market) in ALL_SUBGRAPHS:
        states = _load_states(tag_of(chain, version, market))
        if states.empty:
            log.add("The Graph", f"{chain} {version} {market}", "No data cached for this subgraph", "Market absent from the panel")
            continue
        stale = 0
        for rid, g in states.groupby("rid"):
            # The Ethereum v2 subgraph covers two pools; the id ends with the pool's address provider.
            mkt = "AMM" if rid.endswith(V2_AMM_PROVIDER) else market
            df = _subgraph_reserve(chain, version, mkt, g, log)
            stale += int(((df["state_age_hours"] > 24) & (df["borrowed_qty"] > 0)).sum())
            df["chain"], df["version"], df["market"] = chain, version, mkt
            frames.append(df)
        if version == "v2":
            log.add("The Graph", f"{chain} v2, all reserves", "Recorded supply runs above DefiLlama's figure from 2024 on, as v2 winds down (about 3% apart before then)",
                    "Kept as recorded. Treat late v2 supplied and utilization as approximate; borrowed matches DefiLlama")
        if stale:
            log.add("The Graph", f"{chain} {version} {market}, all reserves",
                    f"{stale:,} reserve-day(s) with debt outstanding where the last on-chain update was more than 24h before the cutoff",
                    "Kept. Amounts exclude interest accrued since that update; that day's average rate reads 0 and the interest lands on the next update day")
    return frames


# ---------------------------------------------------------------- v3 markets with no subgraph


def _rate_series(samples) -> pd.Series:
    """Aave API APY samples -> Series indexed by date (empty but date-indexed if there are none)."""
    samples = samples or []
    return pd.Series([float(x["avgRate"]["value"]) for x in samples],
                     index=pd.DatetimeIndex([pd.Timestamp(x["date"][:10]) for x in samples]), dtype=float)


def api_only_frames(log: GapLog) -> list[pd.DataFrame]:
    """Rates: Aave API daily average APY (last 365 days). Sizes: DefiLlama, per chain and symbol.

    Where DefiLlama's token TVL is negative, supplied is derived from the rates:
    utilization = supply_apr / (borrow_apr * (1 - reserve_factor)), with today's reserve factor.
    """
    markets, pulled = load_raw("aave_api", "v3_markets")
    pulled_day = pd.Timestamp(pulled[:10])
    frames = []
    for m in markets["data"]["markets"]:
        if m["name"] not in API_ONLY_MARKETS:
            continue
        chain, market, slug = API_ONLY_MARKETS[m["name"]]
        tokens = llama_tokens(slug) if slug else {}
        syms = [norm_symbol(r["underlyingToken"]["symbol"]) for r in m["reserves"]]
        for r in m["reserves"]:
            sym_raw, token = r["underlyingToken"]["symbol"], r["underlyingToken"]["address"].lower()
            sym = norm_symbol(sym_raw)
            name = f"{chain} v3 {market} {sym_raw}"
            rf = float(r["borrowInfo"]["reserveFactor"]["value"]) if r["borrowInfo"] else np.nan
            rates = {}
            for kind in ("borrow", "supply"):
                payload, _ = load_raw("aave_api", f"v3_{kind}_apy_{m['name']}_{token}")
                s = _rate_series(payload["data"][f"{kind}APYHistory"])
                rates[kind] = s[s.index < pulled_day]  # drop the incomplete current day
            df = pd.DataFrame({"borrow_apy_api": rates["borrow"], "supply_apy_api": rates["supply"]})
            df["borrow_apr"] = np.log1p(df["borrow_apy_api"])
            df["supply_apr"] = np.log1p(df["supply_apy_api"])

            w = tokens.get((chain, sym))
            if w is not None and syms.count(sym) == 1:
                df = df.join(w, how="outer").sort_index()
                neg = df["tvl_usd"] < 0
                df["supplied_usd"] = (df["tvl_usd"].fillna(0) + df["borrowed_usd"].fillna(0)).where(df["tvl_usd"].notna() | df["borrowed_usd"].notna())
                df["supplied_qty"] = (df["tvl_qty"].fillna(0) + df["borrowed_qty"].fillna(0)).where(df["tvl_qty"].notna() | df["borrowed_qty"].notna())
                df["borrowed_usd"] = df["borrowed_usd"].fillna(0).where(df["supplied_usd"].notna())
                df["borrowed_qty"] = df["borrowed_qty"].fillna(0).where(df["supplied_qty"].notna())
                df["size_source"] = "defillama"
                if neg.any():
                    util = (df["supply_apr"] / (df["borrow_apr"] * (1 - rf)))
                    util = util.where((util > 0) & (util <= 1.02)).clip(upper=1.0)
                    for c in ("usd", "qty"):
                        df.loc[neg, f"supplied_{c}"] = (df[f"borrowed_{c}"] / util)[neg]
                    df.loc[neg, "size_source"] = "defillama_borrowed+derived_supplied"
                    log.add("DefiLlama", name, f"{int(neg.sum())} day(s) with a negative token TVL",
                            f"Supplied derived from rates and today's reserve factor on those days; {int((neg & df['supplied_usd'].isna()).sum())} could not be derived and are missing")
                df["price_usd"] = (df["supplied_usd"] / df["supplied_qty"]).where(df["supplied_qty"] > 0)
                df["price_source"] = "defillama_implied"
            else:
                why = "not tracked by DefiLlama" if not slug else (
                    "two reserves share this symbol on DefiLlama" if syms.count(sym) > 1 else "token missing from DefiLlama's breakdown")
                log.add("DefiLlama", name, f"No size history ({why})", "Rates kept; supplied, borrowed and estimated revenue missing")
                for c in ("supplied_usd", "supplied_qty", "borrowed_usd", "borrowed_qty", "price_usd"):
                    df[c] = np.nan
                df["size_source"] = df["price_source"] = None
            df["utilization"] = np.where(df["supplied_qty"] > 0, df["borrowed_qty"] / df["supplied_qty"], np.nan)
            no_rate = int((df["borrowed_usd"].fillna(0) > 0).sum() - ((df["borrowed_usd"].fillna(0) > 0) & df["borrow_apr"].notna()).sum())
            if no_rate:
                log.add("Aave v3 API", name, f"{no_rate} day(s) with borrowing but no rate (before the API's 365-day window)",
                        "Rates and estimated revenue missing on those days")
            df = df.rename_axis("date").reset_index()
            df["borrow_apr_spot"] = df["supply_apr_spot"] = np.nan
            df["rf_accrued_usd"] = df["state_age_hours"] = np.nan
            df["reserve_factor"] = rf
            df["asset"], df["token_address"] = sym_raw, token
            df["rate_source"] = np.where(df["borrow_apr"].notna(), "aave_api_daily_avg", None)
            df["chain"], df["version"], df["market"] = chain, "v3", market
            log.missing_days("DefiLlama + Aave API", name, df["date"])
            frames.append(df)
    return frames


# ---------------------------------------------------------------- v4 hub assets


def v4_frames(log: GapLog) -> list[pd.DataFrame]:
    """One row per hub asset per day. Daily history only exists for the last six months."""
    import hashlib
    hubs, pulled = load_raw("aave_api", "v4_hub_assets")
    pulled_day = pd.Timestamp(pulled[:10])
    frames = []
    for a in hubs["data"]["hubAssets"]:
        name_id = "v4_hist_" + hashlib.sha1(a["id"].encode()).hexdigest()[:16]
        h, _ = load_raw("aave_api", name_id)
        h = h["data"]
        sym = a["underlying"]["info"]["symbol"]
        chain, market = norm_chain(a["hub"]["chain"]["name"]), f"Hub: {a['hub']['name']}"
        sizes = pd.DataFrame([dict(date=pd.Timestamp(x["date"][:10]), supplied_usd=float(x["deposits"]["value"]),
                                   borrowed_usd=float(x["borrows"]["value"]),
                                   supplied_qty=float(x["depositsAmount"]["amount"]["value"]),
                                   borrowed_qty=float(x["borrowsAmount"]["amount"]["value"]))
                              for x in h["hubSummaryHistory"] or []])
        if sizes.empty:
            continue
        df = sizes.drop_duplicates("date").set_index("date")
        for kind in ("borrow", "supply"):
            s = _rate_series(h[f"{kind}ApyHistory"])
            df[f"{kind}_apr"] = np.log1p(s[s.index < pulled_day])
        # The API pads the window with zero rows before the hub asset existed.
        live = (df["supplied_qty"] > 0).cummax()
        df = df[live].rename_axis("date").reset_index()
        df["utilization"] = np.where(df["supplied_qty"] > 0, df["borrowed_qty"] / df["supplied_qty"], np.nan)
        df["price_usd"] = (df["supplied_usd"] / df["supplied_qty"]).where(df["supplied_qty"] > 0)
        df["borrow_apr_spot"] = df["supply_apr_spot"] = df["rf_accrued_usd"] = df["state_age_hours"] = np.nan
        df["reserve_factor"] = float(a["settings"]["liquidityFee"]["value"])
        df["asset"], df["token_address"] = sym, a["underlying"]["address"].lower()
        df["size_source"] = "aave_v4_api"
        df["rate_source"] = np.where(df["borrow_apr"].notna(), "aave_v4_api_daily_avg", None)
        df["price_source"] = "aave_v4_api"
        df["chain"], df["version"], df["market"] = chain, "v4", market
        log.missing_days("Aave v4 API", f"{chain} v4 {market} {sym}", df["date"])
        frames.append(df)
    log.add("Aave v4 API", "All V4 hub assets", "Daily history starts 2026-05-19 (API serves daily data for six months only); V4 launched 2026-03-30",
            "Earlier days are absent from the pool panel. Chain-level V4 totals for those days are in the DefiLlama columns")
    return frames


# ---------------------------------------------------------------- assemble


def build(log: GapLog) -> pd.DataFrame:
    frames = subgraph_frames(log) + api_only_frames(log) + v4_frames(log)
    panel = pd.concat([f.reindex(columns=[c for c in COLS if c not in ("asset_group", "supply_apy", "borrow_apy", "est_revenue_usd")])
                       for f in frames], ignore_index=True)
    # Same guard as for subgraph data: a negative average rate is a data artefact.
    neg = (panel["borrow_apr"] < -0.001) | (panel["supply_apr"] < -0.001)
    for r in panel[neg].groupby(["chain", "version", "market", "asset"]).size().reset_index().itertuples():
        log.add(r.version == "v4" and "Aave v4 API" or "Aave v3 API", f"{r.chain} {r.version} {r.market} {r.asset}",
                f"{r[5]} day(s) with a negative average rate", "Average rates set to missing on those days")
    panel.loc[neg, ["borrow_apr", "supply_apr"]] = np.nan
    panel["asset_group"] = panel["asset"].map(asset_group)
    panel["supply_apy"] = np.expm1(panel["supply_apr"])
    panel["borrow_apy"] = np.expm1(panel["borrow_apr"])
    # ESTIMATE: one day of borrow interest times the protocol's share. Subgraph markets use the
    # reserve factor in force that day; API-only markets and V4 use today's value on every date.
    # Excludes flash loan fees, liquidation fees and GHO interest.
    panel["est_revenue_usd"] = panel["borrowed_usd"] * panel["borrow_apr"] / 365 * panel["reserve_factor"]
    # GHO interest is excluded by specification (it is minted, not lent from suppliers).
    panel.loc[panel["asset"].str.upper() == "GHO", "est_revenue_usd"] = np.nan

    # Same asset listed twice in one market (e.g. native and bridged USDC both called "USDC"):
    # keep them apart by suffixing the token address.
    key = ["date", "chain", "version", "market", "asset"]
    dup = panel.duplicated(key, keep=False)
    if dup.any():
        pairs = panel.loc[dup, ["chain", "version", "market", "asset", "token_address"]].drop_duplicates()
        main = panel[dup].groupby(["chain", "version", "market", "asset", "token_address"])["supplied_usd"].mean().reset_index()
        main["rank"] = main.groupby(["chain", "version", "market", "asset"])["supplied_usd"].rank(ascending=False, method="first")
        minor = main[main["rank"] > 1]
        for r in minor.itertuples():
            sel = (panel["chain"] == r.chain) & (panel["version"] == r.version) & (panel["market"] == r.market) & (panel["token_address"] == r.token_address)
            new = f"{r.asset} ({r.token_address[:6]})"
            panel.loc[sel, "asset"] = new
            log.add("Panel", f"{r.chain} {r.version} {r.market} {r.asset}", "Two reserves share this symbol",
                    f"The smaller one is renamed '{new}'")
    return panel[COLS].sort_values(key).reset_index(drop=True)


def phase2_subset(panel: pd.DataFrame) -> pd.DataFrame:
    """The 15 pools used in the Phase 2 meeting summary."""
    keys = pd.DataFrame(PHASE2_POOLS, columns=["chain", "version", "market", "group", "token_address"])
    out = panel.merge(keys, on=["chain", "version", "market", "token_address"])
    out["asset_group"] = out.pop("group")
    return out[COLS]


def chain_daily(panel: pd.DataFrame, llama_by_chain: pd.DataFrame) -> pd.DataFrame:
    """Per-chain totals of the pool panel, with DefiLlama's chain figures alongside for comparison."""
    g = panel.groupby(["date", "chain"])
    out = g[["supplied_usd", "borrowed_usd", "est_revenue_usd", "rf_accrued_usd"]].sum(min_count=1)
    out["n_pools"] = g["asset"].size()
    ll = llama_by_chain.set_index(["date", "chain"])[["supplied_usd", "borrowed_usd", "fees_usd", "revenue_usd"]]
    ll.columns = ["defillama_supplied_usd", "defillama_borrowed_usd", "defillama_fees_usd", "defillama_revenue_usd"]
    return out.join(ll, how="outer").reset_index().sort_values(["date", "chain"])
