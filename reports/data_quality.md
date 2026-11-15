# Data quality log

Rebuilt 2026-11-15 05:59 UTC by `python -m aave_pipeline.build`. Nothing is forward filled or interpolated. Every gap found is listed here.

| Source | Series | Issue | Action |
|---|---|---|---|
| DefiLlama protocol/aave-v3 | Scroll TVL and borrowed | 2 missing day(s): 2024-03-20, 2024-03-21 | Left missing |
| DefiLlama protocol/aave-v1 | Ethereum TVL and borrowed | 1 missing day(s): 2025-07-02 | Left missing |
| The Graph | Ethereum Core WBTC | 1388 day(s) with a zero oracle price | Price taken from DefiLlama (USD / quantity) instead; 0 day(s) had no DefiLlama price and USD amounts are missing |
| The Graph | Arbitrum Core USDT | 4 day(s) where the last on-chain update was more than 24h before the cutoff (max 104h) | Kept. Rates are exact; amounts exclude interest accrued since that update |
| The Graph | Monad Core USDC | 137 day(s) with a zero oracle price | Price taken from DefiLlama (USD / quantity) instead; 1 day(s) had no DefiLlama price and USD amounts are missing |
| The Graph | Monad Core USDT0 | 137 day(s) with a zero oracle price | Price taken from DefiLlama (USD / quantity) instead; 1 day(s) had no DefiLlama price and USD amounts are missing |
| The Graph | Monad Core WETH | 137 day(s) with a zero oracle price | Price taken from DefiLlama (USD / quantity) instead; 1 day(s) had no DefiLlama price and USD amounts are missing |
| DefiLlama + Aave API | Plasma Core USDT0 | 30 missing day(s): 2025-10-04, 2025-10-05, 2025-10-06, 2025-10-07, 2025-10-08, 2025-10-09 and 24 more | Left missing |
| Aave v3 API | Plasma Core USDT0 | 15 day(s) with borrowed but no rate (before the API's 365-day window) | Rates, utilization, supplied and estimated revenue left missing |
| DefiLlama protocol/aave-v3 | Plasma Core USDT0 | Per-token TVL is unusable on Plasma (USDT0 is negative), so supplied cannot be read directly | Supplied derived from rates and today's reserve factor; labeled in size_source |
| DefiLlama + Aave API | Plasma Core WETH | 32 missing day(s): 2025-10-16, 2025-10-17, 2025-10-18, 2025-10-19, 2025-10-20, 2025-10-21 and 26 more | Left missing |
| Aave v3 API | Plasma Core WETH | 20 day(s) with borrowed but no rate (before the API's 365-day window) | Rates, utilization, supplied and estimated revenue left missing |
| Derived | Plasma Core WETH | 160 day(s) where derived utilization fell outside (0, 1.02] | Utilization and supplied left missing |
| DefiLlama protocol/aave-v3 | Plasma Core WETH | Per-token TVL is unusable on Plasma (USDT0 is negative), so supplied cannot be read directly | Supplied derived from rates and today's reserve factor; labeled in size_source |
