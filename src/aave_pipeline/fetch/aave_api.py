"""Aave's own GraphQL APIs (v3 and v4). No key needed."""
from ..http import cached_request

V3 = "https://api.v3.aave.com/graphql"

V3_CHAIN_IDS = [1, 42161, 43114, 8453, 56, 42220, 100, 59144, 1088, 10, 137, 534352,
                1868, 146, 324, 9745, 57073, 5000, 4326, 196, 143]

_MARKETS_Q = """{ markets(request:{chainIds:%s}) { name address chain{name chainId}
  reserves { underlyingToken{symbol address decimals} isFrozen isPaused usdExchangeRate
    size{amount{value} usd} supplyInfo{apy{value}}
    borrowInfo{apy{value} total{amount{value} usd} reserveFactor{value} utilizationRate{value}} } } }"""


def v3_markets(refresh: bool = False):
    """Current state of every v3 reserve, including the reserve factor."""
    return cached_request("aave_api", "v3_markets", V3, method="POST",
                          json_body={"query": _MARKETS_Q % V3_CHAIN_IDS}, refresh=refresh)


def v3_apy_history(kind: str, chain_id: int, market: str, token: str, refresh: bool = False):
    """Daily average APY for the last 365 days. kind is 'borrow' or 'supply'."""
    field = {"borrow": "borrowAPYHistory", "supply": "supplyAPYHistory"}[kind]
    q = ('{ %s(request:{market:"%s", underlyingToken:"%s", window:LAST_YEAR, chainId:%d}) '
         '{ avgRate{value} date } }' % (field, market, token, chain_id))
    d = cached_request("aave_api", f"v3_{kind}_apy_{chain_id}_{token.lower()}", V3, method="POST",
                       json_body={"query": q}, refresh=refresh)
    return d["data"][field]
