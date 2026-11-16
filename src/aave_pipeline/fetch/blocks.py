"""Block number at each 00:00 UTC cutoff, per chain, from DefiLlama. No key needed.

One raw file per chain (data/raw/defillama_blocks/<chain>.json) holding every
lookup made so far, each with its own pull time. Only missing days are fetched.
"""
import json
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone


from ..config import RAW

def _lookup(key: str, ts: int, retries: int = 4):
    """One lookup through curl with a hard time limit.

    Each call uses a fresh connection. Reused connections from the Python
    client were observed to freeze for tens of minutes after a few hundred
    requests, ignoring the read timeout.
    """
    url = f"https://coins.llama.fi/block/{key}/{ts}"
    err = None
    for attempt in range(retries):
        try:
            out = subprocess.run(["curl", "-s", "-m", "12", "-w", "\\n%{http_code}", url],
                                 capture_output=True, text=True, timeout=20).stdout
            body, _, code = out.rpartition("\n")
            if code == "200":
                d = json.loads(body)
                d["pulled_at_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
                return ts, d
            err = f"HTTP {code or 'no response'}: {body[:100]}"
            if code.startswith("4") and code != "429":
                return ts, {"error": err}
        except (subprocess.TimeoutExpired, ValueError) as e:
            err = repr(e)[:120]
        time.sleep(2 ** attempt)
    return ts, {"error": err}


def daily_blocks(chain: str, key: str, cutoffs: list[int], refresh: bool = False, workers: int = 4) -> dict[int, dict]:
    """{cutoff timestamp: {"height": block, "timestamp": block time}} for the given cutoffs.

    Lookups run a few at a time in chunks, and the file is saved after every
    chunk, so an interrupted run resumes where it stopped. The service slows
    to a crawl under heavier parallel load.
    """
    path = RAW / "defillama_blocks" / f"{chain.lower().replace(' ', '_')}.json"
    have = {} if refresh or not path.exists() else {int(k): v for k, v in json.loads(path.read_text())["payload"].items()}
    todo = [t for t in cutoffs if t not in have or "height" not in have[t]]
    path.parent.mkdir(parents=True, exist_ok=True)
    for i in range(0, len(todo), 240):
        with ThreadPoolExecutor(workers) as ex:
            for ts, d in ex.map(lambda t: _lookup(key, t), todo[i:i + 240]):
                have[ts] = d
        path.write_text(json.dumps({"pulled_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                    "url": f"https://coins.llama.fi/block/{key}/<timestamp>",
                                    "payload": {str(k): v for k, v in sorted(have.items())}}))
    return {t: have[t] for t in cutoffs if "height" in have.get(t, {})}
