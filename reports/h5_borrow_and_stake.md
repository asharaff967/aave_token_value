# H5 borrow-and-stake: worked example

Built by `make h5` (also part of `make fetch` and `make build`). Numbers come from `data/processed/h5_spread.csv` and `data/processed/h5_capacity.csv`.

## Definitions

- **Spread** = stETH staking yield − WETH variable borrow rate, both annual (APR). The stETH yield is Lido's figure from DefiLlama, taken as the median of the trailing 7 days because single days spike to 10–15%. The WETH rate is the daily average from the pool panel: Ethereum v2 Core until 28 Jan 2023, v3 Core after.
- **Break-even utilization U\*** = the utilization at which the WETH borrow rate, on the rate curve in force that day, equals the stETH yield.
- **Capacity ΔB** = (U\* − U) × pool base = borrowed WETH × (U\* / U − 1), with deposits held fixed. It is the extra WETH that could be borrowed before the spread closes. A negative ΔB is the WETH that would have to be repaid to reopen it.
- **U** is Aave's own definition, debt ÷ (debt + cash in the pool). From v3.1 the cash is the pool's virtual balance, read on-chain at the same block as the 00:00 UTC snapshot.

The rate curve (kink, base rate, slope 1, slope 2) is read from the Aave contracts at each date's block. The Graph's v3 subgraph still reports the curve from before the 2024 rate-contract upgrade (90% kink, 80% slope 2 for WETH), which does not reproduce the rates the pool actually charged.

This is a gross spread. It leaves out gas, the stETH/ETH price risk, liquidation risk and the collateral side of the trade.

## Capacity on three dates

| | 1. 02 Apr 2023 | 2. 19 Apr 2026 | 3. 15 Nov 2026 |
|---|---|---|---|
| What the date shows | Early v3, spread open | rsETH exploit, pool drained | Latest Sunday in the panel |
| stETH yield (7-day median) | 4.50% | 2.41% | 2.26% |
| WETH borrow rate | 3.66% | 8.35% | 2.01% |
| Spread | 0.84% | -5.94% | 0.25% |
| Rate curve: kink / base / slope 1 / slope 2 | 80% / 1.0% / 3.80% / 80% | 92% / 0.0% / 2.35% / 6% | 92% / 0.0% / 2.20% / 6% |
| Rate the curve gives at U (check) | 3.66% | 8.35% | 2.01% |
| WETH borrowed | 120,328 | 2,682,841 | 1,751,399 |
| Utilization U | 56.0% | 100.0% | 84.2% |
| Break-even utilization U\* | 73.7% | 92.1% | 92.1% |
| **Capacity ΔB, WETH** | **+38,071** | **-212,445** | **+163,394** |
| ΔB, USD | $+69M | $-499M | $+289M |
| ΔB as a share of WETH borrowed | +32% | -8% | +9% |

## Spread by year

| Year | Days | Mean | Median | Days above zero |
|---|---|---|---|---|
| 2022 | 239 | 1.41% | 2.12% | 95% |
| 2023 | 365 | 0.82% | 0.75% | 99% |
| 2024 | 366 | 0.51% | 0.50% | 93% |
| 2025 | 365 | 0.15% | 0.19% | 88% |
| 2026 | 320 | 0.01% | 0.19% | 85% |

![Spread chart](charts/h5_spread_steth_weth.png)

## Data quality

| Series | Issue | Action |
|---|---|---|
| Lido stETH yield | 14 one-day spike(s) more than 2 points from the 7-day median: 2022-11-13 (10.2%), 2022-11-14 (10.2%), 2022-11-15 (10.1%), 2022-11-17 (5.5%), 2022-11-18 (5.2%), 2022-11-19 (4.8%), 2022-11-26 (7.7%), 2024-01-04 (5.2%), 2024-08-05 (9.9%), 2025-02-03 (11.8%), 2025-04-07 (7.3%), 2025-10-11 (7.1%), 2026-03-13 (4.6%), 2026-10-30 (15.1%) | Kept in steth_yield_raw; the spread uses the 7-day median |
| stETH − WETH | 5 day(s) without both a 7-day yield and a borrow rate | Left missing |
