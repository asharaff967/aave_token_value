# Phase 1: data source coverage

All endpoints below were tested with real requests on 2026-11-15 between 04:00 and 04:45 UTC.
"Latest" means the latest observation returned at test time. Nothing here is taken from documentation alone.

## Headline findings

1. **No single free source gives everything.** Per-reserve sizes (supplied, borrowed, quantities) are free with full history from DefiLlama. Per-reserve borrow APY and reserve factor are free only for the last 365 days (Aave API). Anything earlier needs a free API key (The Graph) or a slower keyless route (on-chain archive calls).
2. **DefiLlama's lend/borrow history endpoint is paid** (HTTP 402). The free pool chart has supply APY and available liquidity only, with no borrowed amount or borrow APY.
3. **Aave V4 is live** (first data 2026-03-30) on Ethereum, Avalanche, Arc and Base, with about $1.45B supplied and $0.57B borrowed. It has its own API with history.
4. **Live versions:** v3 (22 chains, 24 markets, 317 reserves), v4 (4 chains, 8 hubs, 69 hub assets, 124 spoke reserves), v2 (Ethereum, Polygon, Avalanche; winding down, $19M borrowed), v1 (Ethereum, $0.06M borrowed), Aave Arc (empty), Aave Aptos ($0.2M). Horizon RWA is a v3 market that DefiLlama tracks under its own slug.
5. **The teammate's 14 Nov snapshot reproduces exactly** from DefiLlama's 2026-11-14 00:00 UTC observation (see sanity check).

## Coverage table

| # | Source | Endpoint | What it gives | Earliest | Latest | Frequency | Gaps | Units | Key | Cost | Rate limits |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | DefiLlama TVL | `api.llama.fi/protocol/{slug}` for `aave-v3`, `aave-v2`, `aave-v4`, `aave-v1`, `aave-horizon-rwa`, `aave-aptos`, `aave-arc` | Per chain **and per token**: available liquidity ("TVL" = supplied minus borrowed) and borrowed, in USD and in token quantity. Supplied = TVL + borrowed. | v3: 2022-03-14 (Ethereum v3 2023-01-25). v2: 2020-12-03. v4: 2026-03-30. v1: 2020-05-20 | 2026-11-15 00:00 plus one intraday point | Daily, stamped 00:00 UTC | One found: Scroll 2024-03-20 and 03-21 missing. No others in v3. | USD and token units | No | Free | None published. No rate-limit headers returned. Responses are CDN cached. 7 sequential calls at 1s spacing worked. |
| 2 | DefiLlama TVL | `api.llama.fi/protocol/aave` (parent) | Protocol total and per-chain TVL and borrowed, all versions combined. No per-token detail at parent level. | 2020-05-20 | 2026-11-15 | Daily 00:00 UTC | None found | USD | No | Free | As above |
| 3 | DefiLlama fees | `api.llama.fi/summary/fees/{slug}?dataType=dailyFees` (also `dailyRevenue`, `dailySupplySideRevenue`, `dailyHoldersRevenue`, `dailyProtocolRevenue`); slugs `aave`, `aave-v3`, `aave-v2`, `aave-v4` | Daily fees and revenue, with a **per chain × version breakdown** (`totalDataChartBreakdown`). No per-asset breakdown. | Parent and v2: 2020-12-04. v3: 2022-03-17. v4: 2026-03-30 | 2026-11-15 | Daily. Value stamped at day D 00:00 covers UTC day D. | None found (parent series has every day) | USD | No | Free | As above. `aave-v1` and `aave-horizon-rwa` return 400 (no fees adapter). |
| 4 | DefiLlama yields | `yields.llama.fi/pools` | Current list of pools: 234 `aave-v3` entries on 17 chains, 53 `aave-v4` entries on 4 chains. No `aave-v2`. Includes Umbrella staking entries that are not reserves. | n/a | Current | Snapshot | Pools with very low available liquidity are not listed (234 entries vs 317 reserves) | USD, APY in % | No | Free | As above |
| 5 | DefiLlama yields | `yields.llama.fi/chart/{pool}` | Per pool: `tvlUsd` (available liquidity, not supplied) and supply APY. **No borrowed, no borrow APY.** | Ethereum v3 USDC: 2023-02-06 | 2026-11-15 | Daily, stamped about 23:01 UTC (not 00:00) | None in the pool tested (1,379 consecutive days) | USD, APY in % | No | Free | As above |
| 6 | DefiLlama yields | `yields.llama.fi/chartLendBorrow/{pool}` and `/poolsBorrow` | Would give borrowed and borrow APY history | not available | not available | n/a | n/a | n/a | Paid plan | **Paid (HTTP 402)** | n/a |
| 7 | DefiLlama yields | `yields.llama.fi/lendBorrow` | Current only: supplied, borrowed, borrow APY, LTV per pool | n/a | Current | Snapshot | n/a | USD, % | No | Free | As above |
| 8 | Aave v3 API | `api.v3.aave.com/graphql` → `markets` | Current state of every v3 reserve: supplied, borrowed (USD and quantity), utilization, supply and borrow APY, **reserve factor**, interest rate model parameters, frozen/paused flags. 22 chains incl. **Ink, which DefiLlama does not list**. | n/a | Current | Snapshot | n/a | USD, token units, rates as fractions | No | Free | None published, no headers. All 24 markets returned in a single call. |
| 9 | Aave v3 API | `api.v3.aave.com/graphql` → `borrowAPYHistory`, `supplyAPYHistory` | Per reserve variable borrow APY and supply APY history. **No history of amounts or reserve factor.** | 2025-11-16 (max window is `LAST_YEAR`) | 2026-11-15 | Daily average at `LAST_YEAR` and `LAST_SIX_MONTHS`; hourly at `LAST_WEEK` | None in reserve tested (365 points) | Fraction (0.05 = 5%) | No | Free | As above. The window rolls, so data older than 365 days is lost unless we cache it now. |
| 10 | Aave v4 API | `api.v4.aave.com/graphql` → `hubs`, `hubAssets`, `reserves`, `spokes` | Current state per hub asset and per spoke reserve: supplied, borrowed, APYs, utilization, `liquidityFee` (the V4 equivalent of reserve factor), rate model | n/a | Current | Snapshot | n/a | USD, token units, fractions | No | Free | None published |
| 11 | Aave v4 API | `api.v4.aave.com/graphql` → `hubSummaryHistory`, `borrowApyHistory`, `supplyApyHistory` (also `spokeSummaryHistory`, `protocolHistory`, `assetBorrowHistory`) | Per hub asset history of deposits, borrows, utilization (USD and quantity), borrow and supply APY | 2026-03-23 at weekly resolution | 2026-11-15 | **Daily only for the last 6 months** (from 2026-05-19). `ALL` and `LAST_YEAR` return weekly points. `LAST_MONTH` is 6-hourly. | Daily data for 2026-03-30 to 2026-05-18 is not available from this API (weekly only) | USD, token units, fractions | No | Free | None published. The daily window also rolls. |
| 12 | The Graph | `gateway.thegraph.com/api/subgraphs/id/{id}` (Aave v2 and v3 subgraphs) | Expected: full reserve history incl. rates and reserve factor changes. **Not verified, a key is required.** | untested | untested | Event level | untested | Raw on-chain units (ray, wei) | **Yes** | Free tier, 100k queries/month | Per key |
| 13 | The Graph (old hosted service) | `api.thegraph.com/subgraphs/name/aave/protocol-v3` | Dead: HTTP 301 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| 14 | Dune | `api.dune.com/api/v1/...` | Expected: Aave decoded tables and community queries. **Not verified, a key is required** (HTTP 401 without). | untested | untested | Query dependent | untested | Query dependent | **Yes** | Free tier with monthly credit cap | Per key |
| 15 | Aave legacy API | `aave-api-v2.aave.com/data/rates-history` | Dead: HTTP 301 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| 16 | Public archive RPC | `eth.drpc.org` → `eth_call Pool.getReserveData` at a historical block | Exact on-chain reserve state at any block: rates, indexes, config bitmap (contains reserve factor). Tested at block 17,000,000 (April 2023) for USDC on Ethereum v3: works. | Contract deployment | Current | Any | n/a | Raw on-chain units | No | Free | Unpublished and best effort. `publicnode` and `llamarpc` returned empty, `ankr` requires a key. Only tested on Ethereum. |
| 17 | Coinbase Exchange | `api.exchange.coinbase.com/products/{pair}/candles?granularity=86400` | Daily OHLCV. Candle for day D opens at D 00:00 UTC. | **BTC-USD and ETH-USD: 2020-01-01 or earlier. AAVE-USD: 2020-12-15** | 2026-11-15 | Daily | None in the windows tested | USD | No | Free | Max 300 candles per request. Public limit about 10 req/s per IP. |
| 18 | DefiLlama coins | `coins.llama.fi/chart/coingecko:{id}?start=&span=&period=1d` | Daily price (single price, no OHLCV) | **AAVE: 2020-10-05** (token launch). BTC, ETH earlier. | 2026-11-15 | Daily, stamped within about 36 minutes of 00:00 UTC | First AAVE page returned 222 points for a 500 span, so pagination must follow the last timestamp rather than assume full pages | USD | No | Free | Max 500 points per request **across all coins in the call**, so one coin per call |
| 19 | CoinGecko | `api.coingecko.com/api/v3/coins/{id}/market_chart` | Daily price, market cap, volume | 365 days back only (`days=max` returns HTTP 401, error 10012) | Current | Daily | n/a | USD | No (demo key optional) | Free tier capped at 365 days; full history is paid | About 5 to 15 calls/min without a key |

## Definitions that matter

**DefiLlama "TVL" for a lending protocol is supplied minus borrowed** (liquidity still sitting in the pools). So:

- supplied = TVL + borrowed
- utilization = borrowed / (TVL + borrowed)

**DefiLlama fees vs revenue** (from the methodology returned by the fees endpoint):

| Term | Definition |
|---|---|
| Fees | All borrow interest paid by borrowers, plus flash loan fees, liquidation penalties and bonuses, GHO borrow interest, frontend swap partner fees (Paraswap, then CoW Swap since 23 April 2026) and Chainlink SVR liquidation MEV recapture (from April 2025). For v4: borrow interest plus the protocol share of liquidation bonuses. |
| Revenue (= ProtocolRevenue) | The part of fees that goes to the Aave treasury: the reserve factor share of borrow interest, 100% of GHO interest, the treasury share of liquidation and flash loan fees, partner fees and SVR. |
| SupplySideRevenue | The part of fees paid to suppliers. |
| HoldersRevenue | AAVE buybacks funded by the treasury, "after 9th April 2025". Trailing 30 days is currently 0. |

Our planned estimate (borrowed × borrow rate × reserve factor) covers only the borrow interest line of Revenue, so it should come in below DefiLlama revenue. A first pass on today's snapshot gives about $55M a year, or about $4.5M per 30 days, against DefiLlama's $5.54M.

## Sanity check against the 14 Nov snapshot

| Metric | Teammate figure | DefiLlama at 2026-11-14 00:00 UTC | Live at test time (2026-11-15 ~02:00 to 04:00) | Comment |
|---|---|---|---|---|
| TVL | $15.53B | $15.53B | $14.65B | Exact match on the 14 Nov daily point. The live value is 5.7% lower because TVL fell over the following day (15.99 → 15.53 → 14.85 on 13, 14, 15 Nov). |
| Active loans | $11.59B | $11.60B | $11.05B (DefiLlama), $11.33B (Aave APIs, v3 + v4) | Match on 14 Nov |
| Supplied | $27.12B | $27.13B (TVL + borrowed) | $25.70B (DefiLlama), $27.24B (Aave APIs, v3 + v4) | Match on 14 Nov. See mismatch note below. |
| Fees, trailing 30d | $40.62M | n/a | $41.46M | 2% higher one day later, consistent with a rolling window |
| Revenue, trailing 30d | $5.37M | n/a | $5.54M | 3% higher one day later |
| Ethereum share of TVL | about 82% | n/a | 82.4% | Match |

No large mismatch against the snapshot. Two definitional gaps between sources are worth knowing:

1. **Aave API totals are higher than DefiLlama at the same moment** (supplied $27.24B vs $25.70B). The two were pulled about two hours apart during a falling market, so part of this is timing, and Ink ($0.17B supplied) is in the Aave API but not in DefiLlama. I have not decomposed the rest.
2. **DefiLlama undercounts V4 on Ethereum.** Borrowed on V4 Ethereum is $304.7M on DefiLlama vs $370.0M summed over the five Ethereum hubs in the Aave V4 API. The $65M gap is close to the Sentora hub's $60.3M, so DefiLlama may be missing one hub. That attribution is a guess. Arc, Avalanche and Base match to within 1%.

## Lead checks

| Lead | Result |
|---|---|
| V4 uses Hubs and Spokes | **Confirmed, and live.** 8 hubs: Ethereum has Core, Prime, Plus, Global Dollar, Sentora; Avalanche Core; Arc Core; Base "Coinbase Stocks". 124 spoke reserves draw on 69 hub assets. |
| Revenue chains include Ethereum, Plasma, Base, Monad, Arbitrum, Polygon, Avalanche | **Confirmed.** All seven appear in the DefiLlama fee breakdown. Plasma (from 2025-09-26) and Monad (from 2026-07-03) are covered by every recommended source. Yesterday's revenue order: Ethereum, Base, BSC, Arbitrum, Avalanche, Plasma, Polygon, Monad. |
| TVL peak around 7 Oct 2025 | **Confirmed in the data:** parent TVL series peaks at $45.81B on 2025-10-07. |
| rsETH bridge exploit 18 April 2026 | DefiLlama carries a "KelpDAO hack" hallmark dated 2026-04-18. Primary source check is a Phase 2 task. |
| Buyback start April 2025, pause 19 April 2026 | DefiLlama methodology text says buybacks began "after 9th April 2025", and holders revenue over the last 30 days is 0, which is consistent with a pause. Dates still need a primary source in Phase 2. |

## Coverage by chain (snapshot 2026-11-15 ~04:10 UTC, Aave APIs)

Full reserve list with supplied, borrowed, borrow APY and reserve factor: `data/reference/reserves_snapshot.csv` (386 rows).

| Version | Chain | Markets or hubs | Reserves | Supplied $M | Borrowed $M |
|---|---|---|---|---|---|
| v3 | Ethereum | 4 (Core, Lido/Prime, EtherFi, Horizon) | 94 | 20,829.7 | 8,728.3 |
| v3 | Plasma | 1 | 18 | 1,402.8 | 656.8 |
| v4 | Ethereum | 5 hubs | 47 | 923.5 | 370.0 |
| v3 | Arbitrum | 1 | 20 | 814.8 | 317.6 |
| v3 | Base | 1 | 15 | 776.8 | 327.3 |
| v3 | Monad | 1 | 14 | 450.9 | 197.1 |
| v3 | Avalanche | 1 | 18 | 364.2 | 128.1 |
| v4 | Arc | 1 hub | 5 | 276.7 | 94.3 |
| v3 | BSC | 1 | 8 | 235.3 | 71.2 |
| v3 | X Layer | 1 | 13 | 234.8 | 90.5 |
| v4 | Avalanche | 1 hub | 8 | 223.3 | 98.1 |
| v3 | Mantle | 1 | 10 | 205.6 | 87.6 |
| v3 | Ink | 1 | 14 | 167.7 | 57.7 |
| v3 | Polygon | 1 | 21 | 163.4 | 53.9 |
| v3 | Optimism | 1 | 14 | 62.6 | 25.2 |
| v3 | Gnosis | 1 | 9 | 54.0 | 14.2 |
| v4 | Base | 1 hub | 9 | 25.5 | 7.2 |
| v3 | Linea | 1 | 9 | 10.7 | 4.5 |
| v3 | MegaETH | 1 | 9 | 6.0 | 1.3 |
| v3 | Sonic | 1 | 4 | 5.6 | 1.5 |
| v3 | Celo | 1 | 6 | 3.6 | 0.6 |
| v3 | Scroll | 1 | 5 | 1.5 | 0.2 |
| v3 | zkSync | 1 | 8 | 0.7 | 0.1 |
| v3 | Metis | 1 | 5 | 0.3 | 0.0 |
| v3 | Soneium | 1 | 3 | 0.1 | 0.0 |

Not in the Aave APIs, history from DefiLlama only: v2 on Ethereum, Polygon, Avalanche ($18.5M borrowed in total), v1 on Ethereum, v3 on Fantom (about $1k left), Aave Aptos ($0.2M).

The four largest non-Ethereum v3 chains by supplied are **Plasma, Arbitrum, Base, Monad**. By DefiLlama TVL (supplied minus borrowed) the order is Base, Arbitrum, Plasma, Monad, so the same four either way.

## Recommendation

### Best source per data type

| Data | Source | Why |
|---|---|---|
| Supplied, borrowed, utilization, token quantities per asset × chain × version | DefiLlama `protocol/{version slug}` (row 1) | Free, daily at 00:00 UTC, full history from each deployment's launch, USD and quantities, one call per version |
| Borrow APY, supply APY (v3) | Aave v3 API APY history (row 9) | Free and exact, but only from 2025-11-16 |
| Reserve factor (v3) | Aave v3 API `markets` (row 8), current value | No free keyless source has reserve factor history |
| Everything for v4 | Aave v4 API (rows 10, 11), with DefiLlama `aave-v4` for the daily gap before 2026-05-19 | DefiLlama looks incomplete for V4 Ethereum |
| Protocol TVL and borrowed per chain | DefiLlama `protocol/aave` and version slugs (rows 1, 2) | |
| Fees and revenue per chain × version | DefiLlama fees (row 3) | Only free source with the chain breakdown |
| Prices | Coinbase daily candles (row 17), using the candle **open** as the 00:00 UTC price. Backfill AAVE for 2020-10-05 to 2020-12-14 from DefiLlama coins (row 18), flagged in a source column. | Coinbase is an exchange print at an exact cutoff with BTC and ETH back to 2020-01-01. DefiLlama timestamps drift by up to about 36 minutes. CoinGecko free is capped at 365 days, as you expected. |

"Most chains with the longest history for free": DefiLlama for sizes (21 v3 chains from launch), Aave's API for rates (22 chains, 1 year).

### Realistic sample start

| Series | Start |
|---|---|
| Sizes, v3 | 2022-03-14 on Polygon, Avalanche, Arbitrum, Optimism. Ethereum v3 from 2023-01-25. |
| Sizes, v2 | 2020-12-03 |
| Fees and revenue | 2020-12-04 |
| Prices | BTC and ETH 2020-01-01, AAVE 2020-10-05 |
| Borrow APY and estimated revenue per pool, exact | **2025-11-16** |

For a protocol-level study (borrowed, TVL, fees, revenue, prices) a start of **2023-02-01** gives the full Ethereum v3 era, and 2020-12-04 is possible if v2 is included. For the pool-level revenue ranking the exact window is the last 12 months unless we extend rates (below).

### Decision needed: borrow rate and reserve factor before 2025-11-16

| Option | Cost to you | Result |
|---|---|---|
| A. Last 12 months only | Nothing | Exact rates, enough for tomorrow's charts and the ranking |
| B. Derive earlier borrow APY from DefiLlama supply APY: borrow rate ≈ supply rate × supplied / (borrowed × (1 − reserve factor)), holding reserve factor at today's value | Nothing | Back to about 2023 for pools DefiLlama still lists. An approximation. I would validate it against the exact Aave API rates over the overlapping 12 months and report the error. |
| C. The Graph API key | 5 minutes: create a free key at https://thegraph.com/studio/apikeys/ and put it in `.env` as `THEGRAPH_API_KEY` | Should give exact rate and reserve factor history from launch. Untested until there is a key. |
| D. On-chain archive calls | Nothing, but slow and needs a working public archive RPC per chain | Exact. Only verified on Ethereum. |

My recommendation: A for Phase 2 (meeting tomorrow), then C for Phase 3 with B as the fallback if the subgraph disappoints.

### How V4 fits the schema

It does not map one to one, so here is the proposal. In V4, liquidity and interest rates live at the **hub asset** (for example USDC in the Ethereum Core hub). Spokes are where users hold positions and several spokes borrow from the same hub asset at the same base rate. The protocol's fee (`liquidityFee`) is also set per hub asset. So the hub asset is the unit that corresponds to a v3 reserve.

Proposed schema: add one column, `market`, to the key.

| date | chain | version | market | asset |
|---|---|---|---|---|
| 2026-11-14 | Ethereum | v3 | Core | USDC |
| 2026-11-14 | Ethereum | v3 | Horizon | USDC |
| 2026-11-14 | Ethereum | v4 | Hub: Core | USDC |
| 2026-11-14 | Arc | v4 | Hub: Core | USDC |

The panel you specified (date, chain, version, asset) is then a sum over `market`, with rates weighted by borrowed. Two caveats:

1. The same `market` column solves an existing v3 problem: Ethereum v3 has four markets with separate USDC reserves and separate rates. DefiLlama sizes are only available summed across Core, Lido/Prime and EtherFi, so before the Aave API window the Ethereum v3 rows are market-combined.
2. V4 borrowers pay the hub base rate **plus a user-specific risk premium**. The API's `borrowApy` is the base rate (hub supply APY of 5.65% exceeded borrow APY of 3.31% for Ethereum Core USDC, which only makes sense if suppliers receive more than base interest). So borrowed × borrow rate × liquidity fee will understate V4 revenue. For V4, DefiLlama's `aave-v4` revenue per chain is the better number and the estimate should be labeled as a lower bound.

Spoke-level data (which spoke the borrowing comes from) is available through `spokeSummaryHistory` if the team wants it later. I would leave it out of the main panel.

### Missing or weak

1. Reserve factor history: no free keyless source. Current values only.
2. Borrow APY before 2025-11-16: see the decision above.
3. Ink: in the Aave API ($168M supplied) but absent from DefiLlama, so it has rates for a year but no free size history.
4. V4 daily data between 2026-03-30 and 2026-05-18 exists only on DefiLlama, which appears to miss part of V4 Ethereum.
5. v2, v1, Aptos, Fantom: sizes from DefiLlama, no rates from any free keyless source. Together they are under 0.2% of borrowed today, though v2 matters before 2023.
6. Revenue by asset is not published anywhere free. It will be our estimate, which excludes flash loan fees, liquidation fees, GHO interest and partner fees.
7. Rolling windows: the Aave v3 one-year APY window and the v4 six-month daily window both move forward every day. Pull and cache soon.
8. DefiLlama groups tokens by symbol within a chain, so bridged and native variants with the same symbol are merged.
9. Daily cutoff alignment: DefiLlama sizes and Coinbase opens are at 00:00 UTC. Aave API APYs are daily averages and DefiLlama pool charts are stamped about 23:01 UTC. The transforms will document which day each is assigned to.

## Addendum: The Graph, tested with a key (2026-11-15)

This supersedes row 12 and the "untested" notes above. Subgraph IDs are from Aave's public `protocol-subgraphs` README.

| Deployment | Result | Rate history from |
|---|---|---|
| Ethereum v3 (Core) | Works, 68 reserves | 2023-01-27 |
| Ethereum v3 Lido/Prime | Works, 9 reserves | 2024-07-29 |
| Ethereum v3 EtherFi | Works, 4 reserves | 2024-09-09 |
| Polygon, Avalanche v3 | Works | 2022-03-12 |
| Arbitrum, Optimism v3 | Works | 2022-03-15 / 16 |
| Base v3 | Works | 2023-08-22 |
| Gnosis v3 | Works | 2023-11-07 |
| BNB v3 | Works | 2024-01-23 |
| Scroll v3 | Works | 2024-02-09 |
| ZKsync v3 | Works | 2024-09-20 |
| Linea v3 | Works | 2025-02-11 |
| Sonic v3 | Works | 2025-03-03 |
| X Layer v3 | Works | 2026-03-29 |
| Monad v3 | Works | 2026-07-01 |
| Ethereum v2 | Works, 60 reserves | 2020-11-30 |
| Polygon v2 | Works | 2021-03-31 |
| Avalanche v2 | Works | 2021-10-04 |
| Celo, Ink, MegaETH v3 | Listed but not served ("no allocations") | none |
| Soneium v3 | Indexer error (HTTP 400) | none |
| Plasma, Mantle, Horizon v3 | No subgraph listed | none |

What it gives: point-in-time queries (`reserves(block: {number: N})`) return every reserve's state at a chosen block: variable borrow rate, supply rate, **reserve factor**, total supplied, variable debt, utilization, in raw on-chain units (rates in ray, 1e27; amounts in token base units; reserve factor in basis points). Verified on Ethereum v3 at the 00:00 UTC blocks of 2023-02-01 and 2024-01-01. The block for a timestamp comes from DefiLlama's free `coins.llama.fi/block/{chain}/{timestamp}` (tested for Ethereum only).

Rates are APR as stored on-chain, not compounded APY. Reserve factor history comes from the point-in-time reserve state; the `ReserveConfigurationHistoryItem` entity has no reserve factor field.

Query budget: one query per subgraph per day. About 20 subgraphs × up to 1,700 days is roughly 20,000 queries, inside the free 100,000 per month.

Remaining gaps after adding The Graph:

| Chain | Gap | Size today |
|---|---|---|
| Plasma | Rates missing 2025-09-26 to 2025-11-15 (Aave API covers the rest) | $657M borrowed |
| Celo | Rates missing 2025-04-10 to 2025-11-15 | $0.6M borrowed |
| Ink, Soneium | Rates missing before 2025-11-16; Ink also has no size history | $58M, under $0.1M |
| Mantle, MegaETH | None: launched in 2026, inside the Aave API window | |
| Horizon | Rates from the Aave API only (launched about 2025-11) | $82M borrowed |

## Addendum: findings from the Phase 2 pull (2026-11-15)

1. **DefiLlama per-token figures are unusable on Plasma.** Its Plasma USDT0 "TVL" is negative (about −$371M), so supplied cannot be computed as TVL + borrowed for that token, and Plasma's chain-level supplied is understated ($1.01B vs $1.40B from Aave's API). Borrowed matches Aave's API. For Plasma pools, supplied is derived from rates and labeled in `size_source`.
2. **Subgraph field choice.** `totalATokenSupply` matches Aave's API for total supplied. `totalLiquidity` does not (it gave utilization above 100%) and is not used.
3. **Subgraph oracle price is zero** for WBTC on Ethereum and every reserve on Monad. USD values for those use the price implied by DefiLlama (USD value / quantity), labeled in `price_source`.
4. **Subgraph rates are readings at 00:00 UTC, not daily averages.** At high utilization they can be far above what borrowers paid over the day (USDC on Ethereum read 89% on 12 Dec 2024). The subgraph also stores the borrow index, which would give the exact average rate per day. That is the better input for the Phase 3 revenue estimate.

## Addendum: optional series, coverage check only (2026-11-15)

Tested with real requests. Nothing below is built into the pipeline.

| Series | Source tested | What it gives | Earliest | Latest | Frequency | Key | Cost | Notes |
|---|---|---|---|---|---|---|---|---|
| GHO supply | DefiLlama `stablecoins.llama.fi/stablecoin/118` | Circulating GHO, total and per chain (10 chains) | 2023-07-15 | 2026-11-15 | Daily | No | Free | $263.9M circulating |
| GHO borrow rate | Aave v3 Ethereum subgraph, GHO reserve | Borrow rate history and GHO debt. Reserve factor is 100% | 2023-07-15 | 2026-11-15 | Event level | Yes | Free tier | Rate moved from 1.5% at launch to 4.5% now. The dedicated GHO subgraph (discount and facilitator data) fails with an indexing error. GHO is already a row in the pool panel |
| Flash loan volume and fees | Aave subgraphs: `flashLoans` entity and `lifetimeFlashLoans`, `lifetimeFlashLoanPremium`, `lifetimeFlashLoanProtocolPremium` per reserve | Every flash loan with amount and fee split; cumulative totals per reserve that can be differenced daily | 2023-01-27 (Ethereum v3) | 2026-11-15 | Event level | Yes | Free tier | Same query pattern as the pool panel. Only on chains with a working subgraph |
| Liquidations | Aave subgraphs: `liquidationCalls` entity and `lifetimeLiquidated` per reserve | Every liquidation with collateral, debt, amounts and USD prices | 2023-01-30 (Ethereum v3) | 2026-11-15 | Event level | Yes | Free tier | As above |
| Fee type split (interest vs flash loan vs liquidation) | DefiLlama fees API | The API says a label breakdown exists (`hasLabelBreakdown: true`) but no free endpoint returned it | not available | | | | Probably paid | Rebuild from the subgraph series above instead |
| Safety Module staked | DefiLlama `protocol/aave`, `staking` series | Total USD staked (stkAAVE and related) | 2020-12-03 | 2026-11-15 | Daily | No | Free | $257M. No per-token split in the response |
| Umbrella staked | DefiLlama yields `chart/{pool}` for the four Umbrella pools | Staked USD and APY for USDT, USDC, WETH, GHO on Ethereum | 2026-05-17 | 2026-11-15 | Daily, about 23:00 UTC | No | Free | $136M across the four. History starts later than Umbrella's launch, so early months are missing from this source |
| Buyback dates and amounts | DefiLlama fees, `dailyHoldersRevenue` | USD of AAVE bought per day | 2025-04-09 | 2026-04-19 | Daily | No | Free | 350 days with buybacks, $46.4M in total. Already in `protocol_chain_daily.csv` as `holders_revenue_usd`. Dates match the governance forum |
| ETH staking yield | DefiLlama yields `chart/747c1d2a-c668-4682-b9f9-296708a3dd90` (Lido stETH) | stETH APY | 2022-05-03 | 2026-11-15 | Daily, about 23:00 UTC | No | Free | 2.26% now. Nothing before May 2022 from this source |
| Tokenized stock markets on Base | Aave v4 API, hub "Coinbase Stocks" on Base | Supplied, borrowed and rates for AAPLc, AMZNc, GOOGLc, METAc, MSFTc, NVDAc, TSLAc, SPCXc and USDC | 2026-10-25 (DefiLlama first V4 Base data) | 2026-11-15 | Daily | No | Free | $25.5M supplied; only USDC is borrowed ($7.4M). Already in the pool panel as `Hub: Coinbase Stocks` |
| Native Bitcoin collateral | Aave v3 and v4 reserve lists | None found | | | | | | Every BTC reserve is a wrapped or tokenized form: WBTC ($2.5B), cbBTC ($1.6B), LBTC, tBTC, BTC.b, kBTC, BTCB, FBTC and smaller ones. They are grouped as `BTC` in the panel |

## Addendum: findings from the Phase 3 pull (2026-11-17)

1. **X Layer subgraph has no history.** Its only indexer returns "missing block" for every past block, so it cannot be read at daily cutoffs. X Layer launched on 2026-03-30, inside the Aave v3 API's 365-day rate window, so it is read like Plasma instead: rates from the Aave API, sizes from DefiLlama.
2. **Point-in-time queries.** Every subgraph except X Layer answers `reserves(block: {number: N})`, which returns all reserves at once. The pipeline reads each subgraph at the block nearest every 00:00 UTC cutoff (block numbers from `coins.llama.fi/block/{chain}/{timestamp}`). This also gives the reserve factor in force on each date.
3. **Subgraph oracle prices are not reliable.** Many reserves report a zero price, v2 quotes in ETH, and on some dates the stored price is stale (WETH at $1,782 on 2024-06-01). USD conversion uses DefiLlama's price by token address first.
4. **Treasury accrual (`lifetimeReserveFactorAccrued`)** is not recorded at all on the Base and Monad subgraphs, and elsewhere it includes treasury mints other than interest, so it is lumpy. It is kept only as a rough check.
5. **Panel against DefiLlama on 2026-11-15:** v3 supplied −0.2%, v3 borrowed −0.8%; v4 +13% (DefiLlama undercounts V4 Ethereum, as found in Phase 1); v2 within 10%.
