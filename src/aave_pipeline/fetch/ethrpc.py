"""Ethereum archive reads (eth_call at a past block) for the WETH rate curve.

The Graph's Aave v3 subgraph stops updating the rate-curve fields after the
2024 move to one shared rate contract, so the curve is read from the contracts
at each block instead. Free public endpoints that serve archive calls without a
key are tried in order; set ETH_RPC_URL in .env to use your own. Every response,
including a revert, is cached in data/raw/ethrpc/ and never refetched unless
refresh=True.
"""
from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone

import requests
from dotenv import load_dotenv

from ..config import RAW, ROOT

PUBLIC_RPCS = ["https://eth.drpc.org", "https://gateway.tenderly.co/public/mainnet"]
POOL_V3 = "0x87870Bca3F3fD6335C3F4ce8392D69350B4fA4E2"  # Aave v3 Ethereum Core pool

# 4-byte selectors (keccak of the signature)
GET_RESERVE_DATA = "0x35ea6a75"          # getReserveData(address)
GET_VIRTUAL_BALANCE = "0x6fb07f96"       # getVirtualUnderlyingBalance(address), v3.1+
GET_RATE_DATA = "0x131e889c"             # getInterestRateData(address), shared rate contract, v3.2+
OLD_RATE_GETTERS = {"u_opt": "0x54c365c6",   # OPTIMAL_USAGE_RATIO()
                    "base": "0x34762ca5",    # getBaseVariableBorrowRate()
                    "slope1": "0x0b3429a2",  # getVariableRateSlope1()
                    "slope2": "0xf4202409"}  # getVariableRateSlope2()
RAY = 10 ** 27


def _endpoints() -> list[str]:
    load_dotenv(ROOT / ".env")
    own = os.environ.get("ETH_RPC_URL", "").strip()
    return ([own] if own else []) + PUBLIC_RPCS


def eth_call(name: str, to: str, data: str, block: int, refresh: bool = False) -> str | None:
    """Return the hex result, or None if the call reverted at that block."""
    path = RAW / "ethrpc" / f"{name}.json"
    if path.exists() and not refresh:
        return json.loads(path.read_text())["payload"].get("result")
    body = {"jsonrpc": "2.0", "id": 1, "method": "eth_call", "params": [{"to": to, "data": data}, hex(block)]}
    err = None
    for url in _endpoints():
        for attempt in range(4):
            try:
                r = requests.post(url, json=body, timeout=60)
                if r.status_code == 429 or r.status_code >= 500:
                    err = f"{url}: HTTP {r.status_code}"
                    time.sleep(2 ** attempt)
                    continue
                payload = r.json()
            except (requests.ConnectionError, requests.Timeout, ValueError) as e:
                err = f"{url}: {e!r}"
                time.sleep(2 ** attempt)
                continue
            e = payload.get("error")
            if e and "revert" not in str(e.get("message", "")):
                err = f"{url}: {str(e)[:200]}"  # not archive, rate limited, etc.: try the next endpoint
                break
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"pulled_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                        "url": url, "json_body": body, "payload": payload}))
            time.sleep(0.2)
            return payload.get("result")
    raise RuntimeError(f"ethrpc/{name}: failed ({err})")


def _words(hexstr: str) -> list[int]:
    h = hexstr[2:]
    return [int(h[i:i + 64], 16) for i in range(0, len(h), 64)]


def weth_state_at(token: str, block: int, ts: int, refresh: bool = False) -> dict:
    """Rate curve, current variable rate and virtual cash of one v3 reserve at a block.

    Curve values are fractions (0.92 = 92%). virtual_balance is in token units,
    or None before v3.1, when the pool held no separate virtual balance.
    """
    arg = "0" * 24 + token.lower().removeprefix("0x")
    rd = _words(eth_call(f"v3_reserve_{ts}", POOL_V3, GET_RESERVE_DATA + arg, block, refresh))
    strategy = "0x" + f"{rd[11]:064x}"[24:]  # interestRateStrategyAddress
    out = {"block": block, "strategy": strategy, "variable_rate": rd[4] / RAY}
    shared = eth_call(f"v3_rate_data_{ts}", strategy, GET_RATE_DATA + arg, block, refresh)
    if shared and len(shared) >= 2 + 4 * 64:
        w = _words(shared)
        out.update(u_opt=w[0] / RAY, base=w[1] / RAY, slope1=w[2] / RAY, slope2=w[3] / RAY)
    else:  # one rate contract per reserve, before v3.2
        for k, sel in OLD_RATE_GETTERS.items():
            out[k] = int(eth_call(f"v3_rate_{k}_{ts}", strategy, sel, block, refresh), 16) / RAY
    vb = eth_call(f"v3_virtual_balance_{ts}", POOL_V3, GET_VIRTUAL_BALANCE + arg, block, refresh)
    out["virtual_balance"] = int(vb, 16) / 1e18 if vb and vb != "0x" else None
    return out
