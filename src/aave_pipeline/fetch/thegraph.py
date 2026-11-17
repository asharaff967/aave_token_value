"""Aave subgraphs on The Graph. Needs THEGRAPH_API_KEY in .env.

The key is sent in a header, never written to the raw cache.
"""
import json
import os
import re
import time
from datetime import datetime, timezone

import requests
from dotenv import load_dotenv

from ..config import DAY, RAW, ROOT

RESERVE_FIELDS = ("id symbol decimals underlyingAsset reserveFactor isFrozen lastUpdateTimestamp "
                  "liquidityRate variableBorrowRate totalATokenSupply totalCurrentVariableDebt "
                  "totalPrincipalStableDebt variableBorrowIndex liquidityIndex lifetimeReserveFactorAccrued "
                  "price{priceInEth}")
BATCH = 20  # cutoffs per query


def _query(subgraph_id: str, name: str, query: str, refresh: bool, retries: int = 5, timeout: int = 120):
    path = RAW / "thegraph" / f"{name}.json"
    if path.exists() and not refresh:
        return json.loads(path.read_text())["payload"]
    load_dotenv(ROOT / ".env")
    key = os.environ.get("THEGRAPH_API_KEY")
    if not key:
        raise RuntimeError("THEGRAPH_API_KEY missing. See .env.example.")
    url = f"https://gateway.thegraph.com/api/subgraphs/id/{subgraph_id}"
    err = None
    for attempt in range(retries):
        try:
            r = requests.post(url, json={"query": query}, headers={"Authorization": f"Bearer {key}"}, timeout=timeout)
            if r.status_code == 429 or r.status_code >= 500:
                err = f"HTTP {r.status_code}"
                time.sleep(float(r.headers.get("Retry-After", 2 ** attempt)))
                continue
            payload = r.json()
            if payload.get("errors"):
                err = str(payload["errors"])[:300]
                if "startBlock" in err or "missing block" in err:
                    break  # asking before the subgraph began: not transient
                time.sleep(2 ** attempt)
                continue
            err = None
            break
        except (requests.ConnectionError, requests.Timeout, ValueError) as e:
            err = repr(e)
            time.sleep(2 ** attempt)
    if err is not None:
        raise RuntimeError(f"thegraph/{name}: failed ({err})")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "pulled_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "url": url, "query": query, "payload": payload}))
    time.sleep(0.1)
    return payload


def reserve_info(subgraph_id: str, tag: str, token: str, refresh: bool = False) -> dict:
    """Reserve id, symbol, decimals, current reserve factor and first history timestamp."""
    q = ('{ reserves(where:{underlyingAsset:"%s"}){ id symbol decimals reserveFactor '
         'paramsHistory(first:1,orderBy:timestamp,orderDirection:asc){timestamp} } }' % token.lower())
    rs = _query(subgraph_id, f"{tag}_{token.lower()}_info", q, refresh)["data"]["reserves"]
    if len(rs) != 1:
        raise RuntimeError(f"{tag} {token}: expected 1 reserve, got {len(rs)}")
    return rs[0]


def reserves_at_cutoffs(subgraph_id: str, tag: str, blocks: dict[int, int], refresh: bool = False) -> int:
    """Cache the state of every reserve in a subgraph at each cutoff. Returns cutoffs cached.

    blocks maps a 00:00 UTC cutoff timestamp to the block number at that time.
    Each query asks for the reserves as of several blocks at once. Cutoffs are
    grouped in fixed blocks of BATCH days aligned to the unix epoch, so a
    completed group is immutable and stays cached; the newest, partial group
    is named by its last day so later runs fetch the new days.
    """
    span = BATCH * DAY
    groups: dict[int, list[int]] = {}
    for ts in sorted(blocks):
        groups.setdefault(ts // span, []).append(ts)
    done = 0
    for g, days in sorted(groups.items()):
        name = f"{tag}/state_{days[0]}_{days[-1]}"
        todo = list(days)
        while todo:
            parts = ["t%d: reserves(first:1000,block:{number:%d}){%s}" % (t, blocks[t], RESERVE_FIELDS) for t in todo]
            try:
                _query(subgraph_id, name, "{" + " ".join(parts) + "}", refresh)
                done += len(todo)
                break
            except RuntimeError as e:
                # The subgraph (or the indexer serving it) has no data before some block:
                # drop the cutoffs at or before that block and retry the rest.
                m = re.search(r"startBlock` of manifest (\d+)", str(e))
                if m:
                    todo = [t for t in todo if blocks[t] >= int(m.group(1))]
                    continue
                m = re.search(r"missing block: (\d+)", str(e))
                if m:
                    todo = [t for t in todo if blocks[t] > int(m.group(1))]
                    continue
                raise
    return done


def reserves_needing_prices(tag: str, version: str) -> dict[str, int]:
    """{token address: first cutoff} for reserves whose subgraph oracle price cannot be used.

    v2 oracles quote in ETH, so every v2 reserve qualifies. For v3, any reserve
    that has a balance on a day when the oracle price is zero.
    """
    out: dict[str, int] = {}
    for f in sorted((RAW / "thegraph" / tag).glob("state_*.json")):
        for k, reserves in json.loads(f.read_text())["payload"]["data"].items():
            ts = int(k[1:])
            for r in reserves or []:
                zero = int((r.get("price") or {}).get("priceInEth") or 0) == 0
                if int(r["totalATokenSupply"]) > 0 and (version != "v3" or zero):
                    a = r["underlyingAsset"].lower()
                    out[a] = min(out.get(a, ts), ts)
    return out
