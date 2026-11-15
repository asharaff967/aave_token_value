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
