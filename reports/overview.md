# Overview: full Aave pool panel (Phase 3)

Panel: 411,993 rows, 454 pools, 21 chains, versions v2, v3, v4, 2020-12-01 to 2026-11-17. Daily at 00:00 UTC. Column definitions are in `data_dictionary.md`, gaps in `data_quality.md`.

**Every revenue figure below marked "estimated" is borrowed × average borrow rate × reserve factor.** It excludes flash loan fees, liquidation fees, GHO interest, partner fees and V4 risk premiums. The reserve factor is the one in force each day for markets read from The Graph, and today's value for the rest.

## 1. Top 15 pools by estimated revenue (asset × chain × version)

![o4](charts/o4_top15_pools_est_revenue.png)

Window: 17 Nov 2025 to 16 Nov 2026. Markets on the same chain and version are summed. "Treasury accrual" is what the subgraph records as minted to the Aave treasury for that pool over the same window. It includes items other than interest and is lumpy, so it is a rough check only. It exists only for pools read from The Graph.

| Rank | Asset | Chain | Version | Group | Est. revenue 12m | Share of total | Treasury accrual 12m (subgraph) | Est. revenue 30d | Avg borrowed | Days with data |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | WETH | Ethereum | v3 | ETH | $17,175,076 | 27.7% | $39,536,962 | $971,177 | $4.95B | 365 |
| 2 | USDT | Ethereum | v3 | stables | $12,870,919 | 20.7% | $16,634,986 | $992,486 | $3.09B | 365 |
| 3 | USDC | Ethereum | v3 | stables | $11,501,243 | 18.5% | $19,223,364 | $987,969 | $2.54B | 365 |
| 4 | USDe | Ethereum | v3 | stables | $3,136,858 | 5.1% | $9,161,226 | $16,787 | $363.31M | 365 |
| 5 | USDT0 | Plasma | v3 | stables | $2,202,945 | 3.5% | n/a | $125,021 | $1.03B | 356 |
| 6 | USDe | Plasma | v3 | stables | $1,569,726 | 2.5% | n/a | $38,674 | $192.44M | 363 |
| 7 | DAI | Ethereum | v3 | stables | $1,405,300 | 2.3% | $1,617,550 | $112,373 | $113.04M | 365 |
| 8 | USDC | Base | v3 | stables | $961,964 | 1.5% | n/a | $84,638 | $201.73M | 365 |
| 9 | WETH | Arbitrum | v3 | ETH | $902,435 | 1.5% | $1,403,613 | $29,525 | $254.82M | 365 |
| 10 | RLUSD | Ethereum | v3 | stables | $878,502 | 1.4% | $602,078 | $21,478 | $179.17M | 365 |
| 11 | USDC | Ethereum | v2 | stables | $669,064 | 1.1% | $668,827 | $43,457 | $7.06M | 365 |
| 12 | USDC | Arbitrum | v3 | stables | $649,999 | 1.0% | $714,127 | $53,877 | $167.27M | 365 |
| 13 | WETH | Base | v3 | ETH | $614,617 | 1.0% | n/a | $43,106 | $179.47M | 365 |
| 14 | WAVAX | Avalanche | v3 | other | $466,262 | 0.8% | $535,501 | $29,283 | $64.33M | 365 |
| 15 | USDtb | Ethereum | v3 | stables | $399,615 | 0.6% | $410,834 | $5,492 | $57.50M | 365 |

The top 15 account for 89.2% of estimated revenue across 242 pools with any. The full ranking is in `data/processed/pool_revenue_ranking.csv`.

## 2. Supplied and borrowed by chain

![o1](charts/o1_supplied_borrowed_by_chain_pool_panel.png)

This is the sum of the pool panel, so it starts where pool data starts and omits pools with no size history (see section 5). The DefiLlama version of this chart, which covers every deployment back to 2020, is `charts/a_supplied_borrowed_by_chain.png`.

## 3. Estimated revenue share by chain and by asset group

![o2](charts/o2_est_revenue_share_chain_asset_group.png)

By chain, Ethereum is 81.0% of estimated revenue, followed by Plasma (6.4%) and Arbitrum (3.1%). By asset group: stables 66.7%, ETH 31.8%, other 0.9%, BTC 0.7%. Group assignment per asset is in `data/reference/asset_groups.csv`.

## 4. Utilization and borrow rate for the major assets

![o3](charts/o3_utilization_borrow_apy_major_assets.png)

## 5. Pool panel against DefiLlama

Comparison on 2026-11-15, all chains, by version. Stated test tolerance: 10% on v3 borrowed. Differences are reported, not adjusted.

| Version | Panel supplied | DefiLlama supplied | Gap | Panel borrowed | DefiLlama borrowed | Gap |
|---|---|---|---|---|---|---|
| v2 | $113.34M | $105.01M | +7.9% | $16.36M | $18.07M | -9.4% |
| v3 | $24.55B | $24.60B | -0.2% | $10.54B | $10.62B | -0.8% |
| v4 | $1.45B | $1.28B | +13.3% | $570.66M | $507.16M | +12.5% |

Known reasons for gaps: the panel includes Ink, which DefiLlama does not track; DefiLlama understates Plasma supplied and omits some tokens (USDT0 on Mantle, USDT on Celo), which then have no size in the panel either; DefiLlama's V4 Ethereum figures are lower than Aave's V4 API; v1, Aave Arc, Aptos, Fantom and Harmony are not in the panel.

