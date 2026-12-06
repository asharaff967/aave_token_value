# Data dictionary

All files are in `data/processed/`. All dates are UTC. One observation per day.

## Date conventions

| Kind of value | What a row dated D means |
|---|---|
| Stock (supplied, borrowed, utilization, price, `*_spot` rates, TVL) | State at D 00:00:00 UTC. Subgraph data is read at the block nearest that time (within about 30 seconds) |
| Flow or average (average rates, APYs, `est_revenue_usd`, `rf_accrued_usd`, DefiLlama fees and revenue) | The UTC day starting at D 00:00. It is only observable from D+1 00:00, so the latest date has stocks but no flows. |

For Phase 4: a feature for a week ending Sunday 00:00 may use stocks dated up to that Sunday and flows dated up to the Saturday before.

## pool_panel.parquet / pool_panel.csv

Long format. Key: `date, chain, version, market, asset`. One row per reserve per day.

| Column | Definition | Unit | Source |
|---|---|---|---|
| `date` | Observation date | UTC date | |
| `chain` | Chain name, using DefiLlama's fee-table spelling (`BSC`, `OP Mainnet`, `ZKsync Era`, `Gnosis`, `X Layer`) | text | |
| `version` | Aave version: `v2`, `v3`, `v4` | text | |
| `market` | v2 and v3: the market the reserve belongs to (`Core`, `Prime (Lido)`, `EtherFi`, `Horizon`, and `AMM` on Ethereum v2). v4: the hub, written `Hub: <name>` | text | |
| `asset` | Token symbol as reported on-chain. If two reserves in one market share a symbol, the smaller one carries the first characters of its token address in brackets | text | |
| `asset_group` | `stables`, `ETH`, `BTC` or `other`, assigned from the symbol. Mapping listed in `data/reference/asset_groups.csv` | text | Rule in `transform/pools.py` |
| `token_address` | Address of the underlying token | hex | Subgraph or Aave API |
| `supplied_usd` | Total supplied (deposits plus accrued interest) | USD | `supplied_qty` × `price_usd`. V4: Aave v4 API |
| `borrowed_usd` | Total borrowed. v2 includes stable-rate debt | USD | `borrowed_qty` × `price_usd`. V4: Aave v4 API |
| `supplied_qty` | Total supplied in tokens | tokens | Subgraph `totalATokenSupply`; DefiLlama (TVL + borrowed) for markets with no subgraph; Aave v4 API |
| `borrowed_qty` | Total borrowed in tokens | tokens | Subgraph variable + stable debt; DefiLlama; Aave v4 API |
| `utilization` | `borrowed_qty / supplied_qty` | fraction | Computed |
| `supply_apy` | Average supply rate over the day, compounded: `exp(supply_apr) − 1` | fraction per year | Computed |
| `borrow_apy` | Average variable borrow rate over the day, compounded: `exp(borrow_apr) − 1` | fraction per year | Computed |
| `supply_apr` | Average supply rate over the day, uncompounded | fraction per year | Subgraph: growth of the liquidity index over the day × 365. API markets and V4: `ln(1 + API average APY)` |
| `borrow_apr` | Average variable borrow rate over the day, uncompounded | fraction per year | Subgraph: `ln` of growth of the variable borrow index over the day × 365. API markets and V4: `ln(1 + API average APY)`. For V4 this is the hub base rate and excludes user risk premiums |
| `borrow_apr_spot` | Variable borrow rate in force at D 00:00 | fraction per year | Subgraph only |
| `supply_apr_spot` | Supply rate in force at D 00:00 | fraction per year | Subgraph only |
| `reserve_factor` | Share of borrow interest kept by the protocol. Markets read from The Graph: the value in force on that date. Markets read from the Aave v3 API, and V4 (the hub asset's `liquidityFee`): **today's value on every date** | fraction | Subgraph, Aave v3 API, Aave v4 API |
| `est_revenue_usd` | **ESTIMATE.** `borrowed_usd × borrow_apr / 365 × reserve_factor`. Excludes flash loan fees, liquidation fees, GHO interest, partner fees and V4 risk premiums. For v2 the variable rate is applied to all debt, including stable-rate debt. Missing for GHO rows by specification (GHO's sizes and rates are kept) | USD per day | Computed |
| `rf_accrued_usd` | Tokens minted to the Aave treasury for this reserve over the day, as recorded by the subgraph (change in `lifetimeReserveFactorAccrued` × `price_usd`). It covers the reserve factor share of interest and also other treasury mints, so it is lumpy: single days of several $M occur. Shown as a rough check on the estimate, not as revenue. Missing where the subgraph never records it (Base, Monad) | USD per day | Subgraph only |
| `price_usd` | Token price used for USD conversion | USD | See `price_source` |
| `state_age_hours` | Hours between the last on-chain update of the reserve and the 00:00 cutoff | hours | Subgraph only |
| `size_source` | `thegraph`, `defillama`, `defillama_borrowed+derived_supplied`, `aave_v4_api` | text | |
| `rate_source` | `thegraph_index_daily_avg`, `aave_api_daily_avg`, `aave_v4_api_daily_avg` | text | |
| `price_source` | In order of preference for subgraph markets: `defillama_coins_by_address` (DefiLlama coins API, stamped within about 40 minutes of 00:00), `defillama_implied` (DefiLlama USD value ÷ quantity for that chain, symbol and day), `aave_oracle_via_thegraph` (oracle price stored in the subgraph; last because it was found stale on some dates). `aave_v4_api` for V4 | text | |

Coverage by source:

| Markets | Sizes | Rates | History |
|---|---|---|---|
| v3 on Ethereum (Core, Prime, EtherFi), Polygon, Avalanche, Arbitrum, OP Mainnet, Gnosis, BSC, Base, Scroll, ZKsync Era, Linea, Sonic, Monad; v2 on Ethereum, Polygon, Avalanche | The Graph | The Graph | From each market's launch |
| v3 on Plasma, Mantle, Celo, MegaETH, Soneium, X Layer, and Horizon on Ethereum | DefiLlama | Aave v3 API | Sizes from launch; rates from 2025-11-16 (X Layer, Mantle, MegaETH: from launch) |
| v3 on Ink | none | Aave v3 API | Rates from 2025-11-16 |
| v4 (all hubs) | Aave v4 API | Aave v4 API | From 2026-05-19 |

Not in the panel: v1, Aave Arc, Aave Aptos, v3 on Fantom and Harmony.

## chain_daily.parquet / chain_daily.csv

Key: `date, chain`.

| Column | Definition | Unit | Source |
|---|---|---|---|
| `date`, `chain` | As above | | |
| `supplied_usd` | Sum of `supplied_usd` over the pool panel | USD | pool_panel |
| `borrowed_usd` | Sum of `borrowed_usd` over the pool panel | USD | pool_panel |
| `est_revenue_usd` | Sum of the pool-level estimate. **Estimate**, same exclusions | USD per day | pool_panel |
| `rf_accrued_usd` | Sum of the subgraph treasury accrual | USD per day | pool_panel |
| `n_pools` | Number of panel rows for that chain and day | count | pool_panel |
| `defillama_supplied_usd` | DefiLlama TVL + borrowed, all Aave versions on the chain | USD | DefiLlama `protocol/{slug}` |
| `defillama_borrowed_usd` | DefiLlama borrowed, all Aave versions on the chain | USD | DefiLlama `protocol/{slug}` |
| `defillama_fees_usd` | All fees paid by users: borrow interest, flash loan fees, liquidation penalties, GHO interest, partner fees | USD per day | DefiLlama fees, `dailyFees` |
| `defillama_revenue_usd` | Part of fees kept by the Aave treasury | USD per day | DefiLlama fees, `dailyRevenue` |

## daily_prices.parquet / daily_prices.csv

| Column | Definition | Unit | Source |
|---|---|---|---|
| `date` | Observation date | UTC date | |
| `aave_usd` | AAVE price at 00:00 UTC | USD | See `aave_source` |
| `btc_usd` | BTC price at 00:00 UTC | USD | Coinbase BTC-USD daily candle open |
| `eth_usd` | ETH price at 00:00 UTC | USD | Coinbase ETH-USD daily candle open |
| `aave_source` | `coinbase_open` (from 2020-12-16) or `defillama_coins` (2020-10-05 to 2020-12-15, stamped within about 36 minutes of 00:00) | text | |

## Other files

| File | Contents |
|---|---|
| `pool_revenue_ranking.csv` | Estimated revenue by `asset, chain, version` over the latest 365 days with data, with the subgraph treasury accrual alongside |
| `panel_vs_defillama.csv` | Panel totals against DefiLlama by version on one date, with the percentage gap |
| `protocol_chain_daily.csv` | DefiLlama only, key `date, chain`: `tvl_usd`, `borrowed_usd`, `supplied_usd` (= TVL + borrowed), `fees_usd`, `revenue_usd`, `supply_side_revenue_usd`, `holders_revenue_usd` (AAVE buybacks). All versions, back to 2020 |
| `protocol_chain_version_daily.csv` | The same split by `version` (`v1`, `v2`, `v3`, `v3-horizon`, `v4`, `aptos`, `arc`) |
| `h5_spread.csv` | H5, one row per day from May 2022: `steth_yield_raw` (Lido, DefiLlama), `steth_yield_7d` (trailing 7-day median), `weth_borrow_apr` (daily average; Ethereum v2 Core until 2023-01-27, v3 Core after, named in `version`), `spread` = `steth_yield_7d − weth_borrow_apr`, plus WETH `utilization`, `supplied_qty`, `borrowed_qty`. Annual rates as fractions |
| `h5_capacity.csv` | H5 capacity ΔB on the three dates in `config.H5_DATES`: the on-chain rate curve (`u_opt`, `base`, `slope1`, `slope2`), Aave's utilization (debt ÷ (debt + pool cash)), `breakeven_utilization`, `delta_b_weth`, `delta_b_usd`. Definitions in `reports/h5_borrow_and_stake.md` |
| `pools_phase2_daily.csv` | The 15 pools used in `meeting_summary.md`, same columns as the pool panel |
| `weekly_panel.csv` | One row per week, dated by its Sunday 00:00 UTC cutoff. Week-t returns (`r_aave`, `r_btc`, `r_eth`), `target` (next week's AAVE log return) and every forecasting feature; definitions in `src/aave_pipeline/forecast/weekly.py` and Table 1 of `reports/forecasting.md`. Lending growth is in tokens, each pool valued at its price a week earlier, over pools present in both weeks |
| `forecast_predictions.csv`, `forecast_scores.csv`, `forecast_tests.csv`, `forecast_robustness.csv`, `historical_regressions.csv` | Walk-forward forecasts per test week and model, and the result tables of `reports/forecasting.md` |
| `data/reference/events.csv` | `date, event, source` |
| `data/reference/regulatory_events.csv` | `date, type` (`enforcement` or `clarity`), `event, source` |
| `data/reference/asset_groups.csv` | Every asset symbol with its group |
| `data/reference/reserves_snapshot.csv` | Every v3 and v4 reserve as of 2026-11-15 from the Aave APIs |
