"""Aave subgraphs on The Graph. Needs THEGRAPH_API_KEY in .env.

The key is sent in a header, never written to the raw cache.
"""
import json
import os
import time
from datetime import datetime, timezone

import requests
from dotenv import load_dotenv

from ..config import DAY, RAW, ROOT

FIELDS = ("timestamp variableBorrowRate liquidityRate totalATokenSupply totalCurrentVariableDebt "
          "totalPrincipalStableDebt priceInUsd variableBorrowIndex liquidityIndex lifetimeReserveFactorAccrued")
BATCH = 300  # days per query


def _query(subgraph_id: str, name: str, query: str, refresh: bool, retries: int = 5):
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
            r = requests.post(url, json={"query": query}, headers={"Authorization": f"Bearer {key}"}, timeout=120)
            if r.status_code == 429 or r.status_code >= 500:
                err = f"HTTP {r.status_code}"
                time.sleep(float(r.headers.get("Retry-After", 2 ** attempt)))
                continue
            payload = r.json()
            if payload.get("errors"):
                err = str(payload["errors"])[:200]
                time.sleep(2 ** attempt)
                continue
            break
        except (requests.ConnectionError, requests.Timeout, ValueError) as e:
            err = repr(e)
            time.sleep(2 ** attempt)
    else:
        raise RuntimeError(f"thegraph/{name}: failed after {retries} tries ({err})")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "pulled_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "url": url, "query": query, "payload": payload}))
    time.sleep(0.25)
    return payload


def reserve_info(subgraph_id: str, tag: str, token: str, refresh: bool = False) -> dict:
    """Reserve id, symbol, decimals, current reserve factor and first history timestamp."""
    q = ('{ reserves(where:{underlyingAsset:"%s"}){ id symbol decimals reserveFactor '
         'paramsHistory(first:1,orderBy:timestamp,orderDirection:asc){timestamp} } }' % token.lower())
    rs = _query(subgraph_id, f"{tag}_{token.lower()}_info", q, refresh)["data"]["reserves"]
    if len(rs) != 1:
        raise RuntimeError(f"{tag} {token}: expected 1 reserve, got {len(rs)}")
    return rs[0]


def list_reserves(subgraph_id: str, tag: str, refresh: bool = False) -> list[dict]:
    """Every reserve in a subgraph with its current settings and first history timestamp."""
    q = "{ reserves(first:1000){ id symbol decimals underlyingAsset reserveFactor isFrozen isActive } }"
    reserves = _query(subgraph_id, f"{tag}/_reserves", q, refresh)["data"]["reserves"]
    # First history item per reserve, as top-level aliases (a nested lookup times out on large subgraphs).
    parts = ['r%d: reserveParamsHistoryItems(first:1,orderBy:timestamp,orderDirection:asc,where:{reserve:"%s"}){timestamp}'
             % (i, r["id"]) for i, r in enumerate(reserves)]
    first = _query(subgraph_id, f"{tag}/_first_seen", "{" + " ".join(parts) + "}", refresh)["data"]
    for i, r in enumerate(reserves):
        r["paramsHistory"] = first.get(f"r{i}") or []
    return reserves


def reserve_daily_state(subgraph_id: str, tag: str, reserve_id: str, token: str,
                        start_ts: int, end_ts: int, refresh: bool = False) -> dict[int, dict]:
    """State of one reserve at each 00:00 UTC cutoff in [start_ts, end_ts].

    For each cutoff we take the last on-chain update at or before it. Rates
    only change on updates, so they are exact at the cutoff. Amounts exclude
    interest accrued since that update.
    """
    out = {}
    ts = start_ts
    while ts <= end_ts:
        days = [t for t in range(ts, ts + BATCH * DAY, DAY) if t <= end_ts]
        parts = [
            'd%d: reserveParamsHistoryItems(first:1,orderBy:timestamp,orderDirection:desc,'
            'where:{reserve:"%s",timestamp_lte:%d}){%s}' % (t, reserve_id, t, FIELDS)
            for t in days]
        # A full batch is immutable history. The last, partial batch is named by
        # its end day so a later run fetches the new days.
        name = f"{tag}/{reserve_id}_{days[0]}_{days[-1]}"
        data = _query(subgraph_id, name, "{" + " ".join(parts) + "}", refresh)["data"]
        for t in days:
            items = data.get(f"d{t}") or []
            if items:
                out[t] = items[0]
        ts += BATCH * DAY
    return out
