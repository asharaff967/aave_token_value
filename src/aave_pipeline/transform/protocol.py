"""Protocol-level series per chain from DefiLlama: TVL, borrowed, fees, revenue."""
import pandas as pd

from ..config import LLAMA_FEE_SLUGS
from .common import GapLog, is_cutoff, load_raw, to_date

SKIP_KEYS = {"staking", "pool2", "borrowed"}
# DefiLlama uses different chain labels in different endpoints.
CHAIN_ALIASES = {"Binance": "BSC", "xDai": "Gnosis", "Optimism": "OP Mainnet", "zkSync Era": "ZKsync Era"}


def norm_chain(c: str) -> str:
    return CHAIN_ALIASES.get(c, c)


def chain_tvl(slug: str, version: str, log: GapLog) -> pd.DataFrame:
    """Long frame: date, chain, version, tvl_usd, borrowed_usd, supplied_usd.

    DefiLlama TVL for a lending protocol is supplied minus borrowed, so
    supplied_usd = tvl_usd + borrowed_usd. Only 00:00 UTC points are kept;
    the trailing intraday point is dropped.
    """
    payload, _ = load_raw("defillama", f"protocol_{slug}")
    rows = []
    for key, v in payload["chainTvls"].items():
        if key in SKIP_KEYS or key.endswith("-staking") or key.endswith("-pool2"):
            continue
        chain, kind = (key[:-9], "borrowed_usd") if key.endswith("-borrowed") else (key, "tvl_usd")
        for p in v["tvl"]:
            if is_cutoff(p["date"]):
                rows.append((to_date(p["date"]), norm_chain(chain), kind, p["totalLiquidityUSD"]))
    df = pd.DataFrame(rows, columns=["date", "chain", "kind", "value"])
    wide = df.pivot_table(index=["date", "chain"], columns="kind", values="value", aggfunc="sum").reset_index()
    for c in ["tvl_usd", "borrowed_usd"]:
        if c not in wide:
            wide[c] = float("nan")
    wide["supplied_usd"] = wide["tvl_usd"] + wide["borrowed_usd"].fillna(0)
    wide.insert(2, "version", version)
    for chain, g in wide.groupby("chain"):
        log.missing_days(f"DefiLlama protocol/{slug}", f"{chain} TVL and borrowed", g["date"])
    return wide[["date", "chain", "version", "tvl_usd", "borrowed_usd", "supplied_usd"]]


def chain_fees(log: GapLog) -> pd.DataFrame:
    """Long frame: date, chain, version, fees_usd, revenue_usd, supply_side_revenue_usd, holders_revenue_usd.

    A value dated D is the flow over the UTC day starting at D. The current,
    incomplete day is dropped.
    """
    cols = {"dailyFees": "fees_usd", "dailyRevenue": "revenue_usd",
            "dailySupplySideRevenue": "supply_side_revenue_usd", "dailyHoldersRevenue": "holders_revenue_usd"}
    rows = []
    pulled_day = None
    for slug in LLAMA_FEE_SLUGS:
        if slug == "aave":
            continue  # parent is the sum of the versions; use versions to keep the split
        for dt, col in cols.items():
            payload, pulled = load_raw("defillama", f"fees_{slug}_{dt}")
            pulled_day = pd.Timestamp(pulled[:10])
            for ts, by_chain in payload.get("totalDataChartBreakdown") or []:
                for chain, by_ver in by_chain.items():
                    for ver_name, val in by_ver.items():
                        rows.append((to_date(ts), norm_chain(chain), ver_name.replace("Aave ", "").lower(), col, val))
    df = pd.DataFrame(rows, columns=["date", "chain", "version", "col", "value"])
    df = df[df["date"] < pulled_day]
    wide = df.pivot_table(index=["date", "chain", "version"], columns="col", values="value", aggfunc="sum").reset_index()
    total = wide.groupby("date")["fees_usd"].sum()
    log.missing_days("DefiLlama fees", "all chains, fees", total.index)
    return wide


def build(log: GapLog) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (per chain x version frame, per chain frame summed over versions)."""
    versions = {"aave-v3": "v3", "aave-v2": "v2", "aave-v4": "v4", "aave-v1": "v1",
                "aave-horizon-rwa": "v3-horizon", "aave-aptos": "aptos", "aave-arc": "arc"}
    tvl = pd.concat([chain_tvl(s, v, log) for s, v in versions.items()], ignore_index=True)
    fees = chain_fees(log)
    by_ver = tvl.merge(fees, on=["date", "chain", "version"], how="outer").sort_values(["date", "chain", "version"])
    num = [c for c in by_ver.columns if c.endswith("_usd")]
    # min_count=1 keeps a chain-day NaN when no version reported, instead of a false zero.
    by_chain = by_ver.groupby(["date", "chain"], as_index=False)[num].sum(min_count=1)
    return by_ver, by_chain
