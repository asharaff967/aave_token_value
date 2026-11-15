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


def v3_apy_history(kind: str, chain_id: int, market: str, token: str, refresh: bool = False, market_name: str = ""):
    """Daily average APY for the last 365 days. kind is 'borrow' or 'supply'."""
    field = {"borrow": "borrowAPYHistory", "supply": "supplyAPYHistory"}[kind]
    q = ('{ %s(request:{market:"%s", underlyingToken:"%s", window:LAST_YEAR, chainId:%d}) '
         '{ avgRate{value} date } }' % (field, market, token, chain_id))
    d = cached_request("aave_api", f"v3_{kind}_apy_{market_name or chain_id}_{token.lower()}", V3, method="POST",
                       json_body={"query": q}, refresh=refresh)
    return d["data"][field]


V4 = "https://api.v4.aave.com/graphql"

_HUB_ASSETS_Q = """{ hubAssets(request:{query:{chainIds:%s}}) { id hub{id name chain{name chainId}}
  underlying{address info{symbol decimals}}
  summary{ supplied{amount{value} exchange{value}} borrowed{amount{value} exchange{value}}
           supplyApy{value} borrowApy{value} utilizationRate{value} }
  settings{ liquidityFee{value} } } }"""

_HUB_HISTORY_Q = """{ hubSummaryHistory(request:{query:{hubAssetId:"%(id)s"}, window:LAST_SIX_MONTHS})
    { date deposits{value} borrows{value} utilizationRate{value}
      depositsAmount{amount{value}} borrowsAmount{amount{value}} }
  borrowApyHistory(request:{hubAsset:"%(id)s", window:LAST_SIX_MONTHS}) { date avgRate{value} }
  supplyApyHistory(request:{hubAsset:"%(id)s", window:LAST_SIX_MONTHS}) { date avgRate{value} } }"""


def v4_hub_assets(chain_ids: list[int], refresh: bool = False):
    """Current state of every V4 hub asset, including liquidityFee (V4's reserve factor)."""
    return cached_request("aave_api", "v4_hub_assets", V4, method="POST",
                          json_body={"query": _HUB_ASSETS_Q % chain_ids}, refresh=refresh)


def v4_hub_asset_history(hub_asset_id: str, refresh: bool = False):
    """Daily deposits, borrows and APYs for one hub asset. Daily data only exists for the last six months."""
    import hashlib
    name = "v4_hist_" + hashlib.sha1(hub_asset_id.encode()).hexdigest()[:16]
    return cached_request("aave_api", name, V4, method="POST",
                          json_body={"query": _HUB_HISTORY_Q % {"id": hub_asset_id}}, refresh=refresh)
