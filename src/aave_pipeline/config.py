"""Shared constants: paths, the daily cutoff, and the Phase 2 pool list."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
REFERENCE = ROOT / "data" / "reference"
REPORTS = ROOT / "reports"
CHARTS = REPORTS / "charts"

# One observation per day at 00:00:00 UTC. Stocks (supplied, borrowed, rates,
# prices) are the state at that instant. Flows (fees, revenue) dated D cover
# the UTC day that starts at D 00:00.
CUTOFF = "00:00 UTC"
DAY = 86400

LLAMA_VERSION_SLUGS = ["aave-v3", "aave-v2", "aave-v4", "aave-v1", "aave-horizon-rwa", "aave-aptos", "aave-arc"]
LLAMA_FEE_SLUGS = ["aave", "aave-v3", "aave-v2", "aave-v4"]

# The Graph subgraph ids, from https://github.com/aave/protocol-subgraphs
SUBGRAPHS = {
    ("Ethereum", "v3", "Core"): "Cd2gEDVeqnjBn1hSeqFMitw8Q1iiyV9FYUZkLNRcL87g",
    ("Arbitrum", "v3", "Core"): "DLuE98kEb5pQNXAcKFQGQgfSQ57Xdou4jnVbAEqMfy3B",
    ("Base", "v3", "Core"): "GQFbb95cE6d8mV989mL5figjaGaKCQB3xqYrr1bRyXqF",
    ("Monad", "v3", "Core"): "H36q2dDvJHQP1A2ayzL1XpjoB5aKuMZcB8iLa7nR3X3D",
}

# Aave v3 API identifiers (chain id, pool address) for chains with no subgraph.
AAVE_API_MARKETS = {
    ("Plasma", "v3", "Core"): (9745, "0x925a2A7214Ed92428B5b1B090F80b25700095e12"),
}

# Phase 2 pools: (chain, version, market, asset_group, underlying token address).
# asset_group is the asset the team asked for; the on-chain symbol can differ
# (USDT0 is the bridged form of USDT on newer chains).
# Not listed on Aave v3, so absent: USDT and WBTC on Base, WBTC on Monad,
# USDC and WBTC on Plasma.
PHASE2_POOLS = [
    ("Ethereum", "v3", "Core", "USDC", "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48"),
    ("Ethereum", "v3", "Core", "USDT", "0xdac17f958d2ee523a2206206994597c13d831ec7"),
    ("Ethereum", "v3", "Core", "WETH", "0xc02aaa39b223fe8d0a0e5c4f27ead9083c756cc2"),
    ("Ethereum", "v3", "Core", "WBTC", "0x2260fac5e5542a773aa44fbcfedf7c193bc2c599"),
    ("Arbitrum", "v3", "Core", "USDC", "0xaf88d065e77c8cc2239327c5edb3a432268e5831"),
    ("Arbitrum", "v3", "Core", "USDT", "0xfd086bc7cd5c481dcc9c85ebe478a1c0b69fcbb9"),
    ("Arbitrum", "v3", "Core", "WETH", "0x82af49447d8a07e3bd95bd0d56f35241523fbab1"),
    ("Arbitrum", "v3", "Core", "WBTC", "0x2f2a2543b76a4166549f7aab2e75bef0aefc5b0f"),
    ("Base", "v3", "Core", "USDC", "0x833589fcd6edb6e08f4c7c32d4f71b54bda02913"),
    ("Base", "v3", "Core", "WETH", "0x4200000000000000000000000000000000000006"),
    ("Monad", "v3", "Core", "USDC", "0x754704bc059f8c67012fed69bc8a327a5aafb603"),
    ("Monad", "v3", "Core", "USDT", "0xe7cd86e13ac4309349f30b3435a9d337750fc82d"),
    ("Monad", "v3", "Core", "WETH", "0xee8c0e9f1bffb4eb878d8f15f368a02a35481242"),
    ("Plasma", "v3", "Core", "USDT", "0xb8ce59fc3717ada4c02eadf9682a9e934f625ebb"),
    ("Plasma", "v3", "Core", "WETH", "0x9895d81bb462a195b4922ed7de0e3acd007c32cb"),
]

# DefiLlama token symbols for the pools whose sizes come from DefiLlama.
LLAMA_SYMBOL = {("Plasma", "USDT"): "USDT0", ("Plasma", "WETH"): "WETH"}

FOCUS_CHAINS = ["Ethereum", "Arbitrum", "Base", "Plasma", "Monad"]


# ---- Phase 3: every reserve ------------------------------------------------
# Chain names follow DefiLlama's fee tables so the panel joins to them directly.
ALL_SUBGRAPHS = {
    ("Ethereum", "v3", "Core"): "Cd2gEDVeqnjBn1hSeqFMitw8Q1iiyV9FYUZkLNRcL87g",
    ("Ethereum", "v3", "Prime (Lido)"): "5vxMbXRhG1oQr55MWC5j6qg78waWujx1wjeuEWDA6j3",
    ("Ethereum", "v3", "EtherFi"): "8o4HGApJkAqnvxAHShG4w5xiXihHyL7HkeDdQdRUYmqZ",
    ("Polygon", "v3", "Core"): "Co2URyXjnxaw8WqxKyVHdirq9Ahhm5vcTs4dMedAq211",
    ("Avalanche", "v3", "Core"): "2h9woxy8RTjHu1HJsCEnmzpPHFArU33avmUh4f71JpVn",
    ("Arbitrum", "v3", "Core"): "DLuE98kEb5pQNXAcKFQGQgfSQ57Xdou4jnVbAEqMfy3B",
    ("OP Mainnet", "v3", "Core"): "DSfLz8oQBUeU5atALgUFQKMTSYV9mZAVYp4noLSXAfvb",
    ("Gnosis", "v3", "Core"): "HtcDaL8L8iZ2KQNNS44EBVmLruzxuNAz1RkBYdui1QUT",
    ("BSC", "v3", "Core"): "7Jk85XgkV1MQ7u56hD8rr65rfASbayJXopugWkUoBMnZ",
    ("Base", "v3", "Core"): "GQFbb95cE6d8mV989mL5figjaGaKCQB3xqYrr1bRyXqF",
    ("Scroll", "v3", "Core"): "74JwenoHZb2aAYVGCCSdPWzi9mm745dyHyQQVoZ7Sbub",
    ("ZKsync Era", "v3", "Core"): "ENYSc8G3WvrbhWH8UZHrqPWYRcuyCaNmaTmoVp7uzabM",
    ("Linea", "v3", "Core"): "Gz2kjnmRV1fQj3R8cssoZa5y9VTanhrDo4Mh7nWW1wHa",
    ("Sonic", "v3", "Core"): "FQcacc4ZJaQVS9euWb76nvpSq2GxavBnUM6DU6tmspbi",
    ("Monad", "v3", "Core"): "H36q2dDvJHQP1A2ayzL1XpjoB5aKuMZcB8iLa7nR3X3D",
    ("Ethereum", "v2", "Core"): "8wR23o1zkS4gpLqLNU4kG3JHYVucqGyopL5utGxP2q1N",
    ("Polygon", "v2", "Core"): "H1Et77RZh3XEf27vkAmJyzgCME2RSFLtDS2f4PPW6CGp",
    ("Avalanche", "v2", "Core"): "EZvK18pMhwiCjxwesRLTg81fP33WnR6BnZe5Cvma3H1C",
}

# v3 markets with no working subgraph: Aave API market name -> (chain, market, DefiLlama slug).
# Rates come from the Aave API (last 365 days), sizes from DefiLlama.
API_ONLY_MARKETS = {
    "AaveV3Plasma": ("Plasma", "Core", "aave-v3"),
    "AaveV3Mantle": ("Mantle", "Core", "aave-v3"),
    "AaveV3Celo": ("Celo", "Core", "aave-v3"),
    "AaveV3MegaETH": ("MegaETH", "Core", "aave-v3"),
    "AaveV3Soneium": ("Soneium", "Core", "aave-v3"),
    "AaveV3Ink": ("Ink", "Core", None),  # not tracked by DefiLlama
    # X Layer has a subgraph, but its only indexer keeps no history (every past-block query fails).
    # The market launched 2026-03-30, so the API's 365-day rate window covers its whole life.
    "AaveV3XLayer": ("X Layer", "Core", "aave-v3"),
    "AaveV3EthereumHorizon": ("Ethereum", "Horizon", "aave-horizon-rwa"),
}

V4_CHAIN_IDS = [1, 5042, 8453, 43114]

# Not in the pool panel (sizes are in the DefiLlama chain series only):
# v1 Ethereum, Aave Arc, Aave Aptos, v3 Fantom and Harmony. Together under 0.1% of borrowed.

# First 00:00 UTC cutoff to request per subgraph (the day after its first indexed activity).
SUBGRAPH_START = {
    ("Ethereum", "v3", "Core"): "2023-01-28", ("Ethereum", "v3", "Prime (Lido)"): "2024-07-30",
    ("Ethereum", "v3", "EtherFi"): "2024-09-10", ("Polygon", "v3", "Core"): "2022-03-13",
    ("Avalanche", "v3", "Core"): "2022-03-13", ("Arbitrum", "v3", "Core"): "2022-03-17",
    ("OP Mainnet", "v3", "Core"): "2022-03-16", ("Gnosis", "v3", "Core"): "2023-11-08",
    ("BSC", "v3", "Core"): "2024-01-24", ("Base", "v3", "Core"): "2023-08-23",
    ("Scroll", "v3", "Core"): "2024-02-10", ("ZKsync Era", "v3", "Core"): "2024-09-21",
    ("Linea", "v3", "Core"): "2025-02-12", ("Sonic", "v3", "Core"): "2025-03-04",
    ("Monad", "v3", "Core"): "2026-07-02",
    ("Ethereum", "v2", "Core"): "2020-12-01", ("Polygon", "v2", "Core"): "2021-04-01",
    ("Avalanche", "v2", "Core"): "2021-10-05",
}

# Our chain name -> DefiLlama key for coins.llama.fi/block/{key}/{timestamp}
LLAMA_BLOCK_CHAIN = {
    "Ethereum": "ethereum", "Polygon": "polygon", "Avalanche": "avax", "Arbitrum": "arbitrum",
    "OP Mainnet": "optimism", "Gnosis": "xdai", "BSC": "bsc", "Base": "base", "Scroll": "scroll",
    "ZKsync Era": "era", "Linea": "linea", "Sonic": "sonic", "Monad": "monad",
}

# H5 borrow-and-stake worked example (Ethereum WETH vs. Lido stETH).
LIDO_STETH_POOL = "747c1d2a-c668-4682-b9f9-296708a3dd90"  # DefiLlama yields pool id
WETH_ETHEREUM = "0xc02aaa39b223fe8d0a0e5c4f27ead9083c756cc2"
H5_V3_FROM = "2023-01-28"  # WETH rate comes from v3 Core from this day, v2 Core before it
# Capacity dates, all Sundays at 00:00 UTC: early v3 with the spread open; the
# rsETH exploit, when the WETH rate spiked; the latest Sunday in the panel.
H5_DATES = ["2023-04-02", "2026-04-19", "2026-11-15"]
