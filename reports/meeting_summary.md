# Meeting summary: Aave data pull (Phase 2)

Built from cached raw data pulled on 2026-11-15 UTC. All series are daily at 00:00 UTC. Rebuild with `make build`.

## 1. Sources used

| Source | Used for | Earliest | Latest | Frequency | Units | Key | Cost | Gaps and limits |
|---|---|---|---|---|---|---|---|---|
| DefiLlama `protocol/{slug}` | TVL and borrowed per chain and version; supplied = TVL + borrowed | v2 2020-12-03, v3 2022-03-14, v4 2026-03-30 | 2026-11-15 | Daily, 00:00 UTC | USD | No | Free | Scroll missing 2 days in March 2024. Ink is not tracked. Plasma supplied is understated. |
| DefiLlama `summary/fees/{slug}` | Fees and revenue per chain and version | 2020-12-04 | 2026-11-14 | Daily, UTC day | USD | No | Free | None found. No per-asset breakdown. |
| The Graph, Aave v3 subgraphs | Per-pool supplied, borrowed, utilization, borrow and supply rate on Ethereum, Arbitrum, Base, Monad | Arbitrum 2022-03-17, Ethereum 2023-01-28, Base 2023-08-23, Monad 2026-07-02 | 2026-11-15 | Sizes at 00:00 UTC; rates averaged over each UTC day | Token units, on-chain rates | Yes | Free tier | No subgraph for Plasma. Oracle price is zero for Ethereum WBTC and all Monad reserves, so USD there uses DefiLlama prices. |
| Aave v3 API | Current reserve factors; Plasma borrow and supply APY | 2025-11-16 (rates) | 2026-11-15 | Daily average | Fractions | No | Free | Rates only go back 365 days. No reserve factor history. |
| Coinbase Exchange candles | AAVE, BTC, ETH price at 00:00 UTC (daily open) | BTC, ETH 2020-01-01; AAVE 2020-12-16 | 2026-11-15 | Daily | USD | No | Free | None found |
| DefiLlama coins | AAVE price before the Coinbase listing | 2020-10-05 | 2020-12-15 | Daily, within ~36 min of 00:00 | USD | No | Free | 71 days, flagged in `aave_source` |

Full test results for every source considered are in `coverage.md`. Gaps are logged in `data_quality.md`.

## 2. Charts

### a. Total supplied vs total borrowed, by chain

![a](charts/a_supplied_borrowed_by_chain.png)

Supplied peaked at $75.74B on 07 Oct 2025 and borrowed at $30.58B on 19 Sep 2025; on 15 Nov 2026 they were $25.99B and $11.14B. Ethereum held 81.6% of supplied and 80.4% of borrowed on that date.

### b. Revenue share by chain, latest 12 months

![b](charts/b_revenue_share_by_chain.png)

From 15 Nov 2025 to 14 Nov 2026, Ethereum produced 82.5% of DefiLlama revenue ($71.79M). The next three were Plasma (4.6%), Arbitrum (3.5%) and Base (2.5%).

### c. USDC utilization and borrow APY on Ethereum

![c](charts/c_usdc_ethereum_utilization_apy.png)

In the 30 days before the rsETH exploit, utilization averaged 79.2% and borrow APY 3.4%; in the 30 days after, 95.7% and 6.6%. The highest daily average in the sample is 25.6% on 09 Dec 2024.

### d. AAVE price against total borrowed, indexed

![d](charts/d_aave_price_vs_borrowed_indexed.png)

With both set to 100 on 05 Oct 2020, total borrowed stood at 4,560 and the AAVE price at 190 on 15 Nov 2026. Borrowed peaked at 12,511 (19 Sep 2025) and the AAVE price at 1,191 (19 May 2021).

## 3. Pulled pools ranked by estimated revenue, latest 30 days

**This is an estimate, not reported revenue.** Window: 18 Oct 2026 to 16 Nov 2026. Each day: borrowed at 00:00 UTC × average borrow rate over that day (APR) ÷ 365 × reserve factor, summed over the window. The reserve factor is the one in force each day (today's value for Plasma). It excludes flash loan fees, liquidation fees, GHO interest and partner fees. The treasury accrual column is what the subgraph records as minted to the Aave treasury for that pool. It includes items other than interest and is lumpy, so treat it as a rough check on the estimate.

| Rank | Chain | Version | Market | Asset | Est. revenue 30d | Treasury accrual 30d (subgraph) | Avg borrowed | Avg borrow APY | Avg utilization | Reserve factor | Days |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Ethereum | v3 | Core | USDT | $992,486 | $1,383,066 | $2.43B | 5.09% | 90.1% | 10% | 30 |
| 2 | Ethereum | v3 | Core | USDC | $984,835 | $1,181,157 | $2.36B | 5.21% | 96.0% | 10% | 30 |
| 3 | Ethereum | v3 | Core | WETH | $962,531 | $1,585,539 | $3.91B | 2.02% | 81.5% | 15% | 30 |
| 4 | Plasma | v3 | Core | USDT0 | $125,021 | n/a | $686.93M | 4.86% | 92.7% | 5% | 28 |
| 5 | Base | v3 | Core | USDC | $84,638 | n/a | $174.97M | 6.07% | 91.1% | 10% | 30 |
| 6 | Monad | v3 | Core | USDC | $64,124 | n/a | $133.34M | 6.00% | 92.1% | 10% | 30 |
| 7 | Arbitrum | v3 | Core | USDC | $53,877 | $194,786 | $167.40M | 4.00% | 80.0% | 10% | 30 |
| 8 | Base | v3 | Core | WETH | $43,106 | n/a | $172.95M | 2.04% | 80.7% | 15% | 30 |
| 9 | Arbitrum | v3 | Core | WETH | $29,525 | $145,397 | $122.89M | 1.96% | 56.4% | 15% | 30 |
| 10 | Monad | v3 | Core | USDT0 | $25,697 | n/a | $59.08M | 5.44% | 87.5% | 10% | 30 |
| 11 | Arbitrum | v3 | Core | USDT | $13,649 | $56,925 | $38.66M | 4.39% | 84.3% | 10% | 30 |
| 12 | Ethereum | v3 | Core | WBTC | $6,965 | $32,149 | $53.96M | 0.31% | 2.1% | 50% | 30 |
| 13 | Arbitrum | v3 | Core | WBTC | $3,264 | $31,828 | $10.90M | 0.73% | 4.5% | 50% | 30 |
| 14 | Monad | v3 | Core | WETH | $844 | n/a | $3.53M | 1.95% | 79.0% | 15% | 30 |
| 15 | Plasma | v3 | Core | WETH | $68 | n/a | $0.39M | 0.45% | 16.7% | 50% | 28 |

These 15 pools sum to $3,390,631. DefiLlama revenue for the whole protocol over the 30 days to 14 Nov 2026 is $5.54M, which also covers all other pools and the fee types excluded above. The ranking across every pool is in `overview.md`.

Requested pools that do not exist on Aave v3: USDT and WBTC on Base, WBTC on Monad, USDC and WBTC on Plasma. USDT on Monad and Plasma is the bridged token USDT0.

## 4. Sanity check against the 14 Nov 2026 snapshot

Our figures are the DefiLlama values at 2026-11-14 00:00 UTC, summed over all versions. Trailing 30 days means the 30 full UTC days ending 13 Nov.

| Metric | Snapshot | Ours | Difference |
|---|---|---|---|
| TVL | $15.53B | $15.53B | +0.0% |
| Supplied | $27.12B | $27.13B | +0.0% |
| Active loans | $11.59B | $11.60B | +0.1% |
| Fees, trailing 30d | $40.62M | $40.62M | -0.0% |
| Revenue, trailing 30d | $5.37M | $5.37M | -0.1% |
| Ethereum share of TVL | about 82% | 82.4% | +0.4 pts |

No large mismatch. Two definitional points to keep in mind:

1. DefiLlama TVL is supplied minus borrowed, so supplied = TVL + active loans.
2. DefiLlama understates Plasma. Its Plasma USDT0 balance is negative, and its Plasma supplied ($1.01B on 14 Nov) is well below the $1.40B Aave's own API reported on 15 Nov. This affects the Plasma band in chart a, not the revenue figures.

## Events marked on the charts

| Date | Event | Source |
|---|---|---|
| 2025-04-09 | AAVE buyback program starts (first buybacks on secondary markets) | Aave governance forum, [ARFC] Aavenomics implementation: Part one, post 37 by MarcZeller dated 2025-04-09: 'the first buybacks on secondary markets happening today'. https://governance.aave.com/t/arfc-aavenomics-implementation-part-one/21248/37 |
| 2025-10-07 | Aave TVL peak ($45.81B) | Computed: maximum of the DefiLlama api.llama.fi/protocol/aave daily TVL series (data/raw/defillama/protocol_aave.json) |
| 2026-04-18 | rsETH bridge exploit (Kelp LayerZero route); Aave freezes rsETH markets | Aave governance forum, 'rsETH incident - 2026-04-18' by LlamaRisk, posted 2026-04-18: Guardian freezes began 18:52 UTC. https://governance.aave.com/t/24481 |
| 2026-04-19 | AAVE buybacks paused | Aave governance forum, [ARFC] Pause AAVE Buybacks by TokenLogic, 2026-04-22: 'AAVE buybacks are paused effective April 19, 2026'. https://governance.aave.com/t/arfc-pause-aave-buybacks/24686 |

All four leads were verified. The buyback start is dated to the day (9 April 2025) from the governance forum.
