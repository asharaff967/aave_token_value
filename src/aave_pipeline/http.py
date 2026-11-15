"""Cached HTTP helper shared by every fetch module.

Every response is written to data/raw/<source>/<name>.json wrapped with the
pull timestamp (UTC). A cached file is never refetched unless refresh=True.
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"

_last_call: dict[str, float] = {}


def cached_request(
    source: str,
    name: str,
    url: str,
    *,
    method: str = "GET",
    params: dict | None = None,
    json_body: dict | None = None,
    refresh: bool = False,
    min_interval: float = 0.5,
    retries: int = 5,
    timeout: int = 120,
):
    """Return the parsed JSON payload for a request, using the raw cache.

    min_interval is the minimum seconds between calls to the same source
    (simple client-side rate limit). Retries use exponential backoff and
    honour Retry-After on HTTP 429.
    """
    path = RAW / source / f"{name}.json"
    if path.exists() and not refresh:
        return json.loads(path.read_text())["payload"]

    wait = min_interval - (time.time() - _last_call.get(source, 0.0))
    if wait > 0:
        time.sleep(wait)

    last_err = None
    for attempt in range(retries):
        try:
            _last_call[source] = time.time()
            r = requests.request(method, url, params=params, json=json_body, timeout=timeout)
            if r.status_code == 429 or r.status_code >= 500:
                delay = float(r.headers.get("Retry-After", 2 ** attempt))
                last_err = f"HTTP {r.status_code}"
                time.sleep(delay)
                continue
            r.raise_for_status()
            payload = r.json()
            break
        except (requests.ConnectionError, requests.Timeout, ValueError) as e:
            last_err = repr(e)
            time.sleep(2 ** attempt)
    else:
        raise RuntimeError(f"{source}/{name}: failed after {retries} tries ({last_err})")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "pulled_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "url": url,
        "params": params,
        "json_body": json_body,
        "payload": payload,
    }))
    return payload
