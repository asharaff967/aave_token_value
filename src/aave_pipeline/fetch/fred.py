"""FRED (St. Louis Fed) daily series as CSV. No key needed.

The response is CSV, not JSON, so it is cached as text inside the usual
data/raw/<source>/<name>.json wrapper with its pull time.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

import requests

from ..config import RAW

SRC = "fred"
URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"


def series(series_id: str, refresh: bool = False) -> str:
    """Return the CSV text for one FRED series, for example DTB3 (3-month T-bill, percent)."""
    path = RAW / SRC / f"{series_id}.json"
    if path.exists() and not refresh:
        return json.loads(path.read_text())["payload"]
    r = requests.get(URL, params={"id": series_id}, timeout=60)
    r.raise_for_status()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "pulled_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "url": URL, "params": {"id": series_id}, "payload": r.text,
    }))
    return r.text
