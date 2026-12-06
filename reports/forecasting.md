# Forecasting and pricing-model results (H2, H3, H4)

Rebuilt 2026-12-06 04:04 UTC by `make models` from `data/processed/`. Code: `src/aave_pipeline/forecast/`. Weekly panel: `data/processed/weekly_panel.csv`.

Sample: 197 weeks ending Sunday 00:00 UTC, 12 Feb 2023 to 15 Nov 2026; 196 have a realized next-week return. Walk-forward test weeks: 149 (2024Q1 to 2026Q4, 12 quarterly folds, first training window ends 31 Dec 2023).

## Headline

- **H4 (forecasting): not supported.** No estimated model beats the historical-mean forecast out of sample. With OLS, M1 scores R²ₒₛ = -10.5% and M2 -44.3%. Lasso drops every feature in every fold, so it reproduces the historical mean (0.0%); Ridge shrinks almost as far (M2 -0.08%). Only the zero forecast is positive (1.6%), because training windows had a positive average return and test weeks did not. M2 does not beat M1 (Clark-West p = 0.846 with Ridge).
- **H2 (loans vs. TVL): weak support in sample, none out of sample.** In the historical regression, loan growth in tokens has t = 2.02 (5% level) and TVL growth in tokens t = 1.84 (10% level); dollar TVL also reaches t = 2.00 but mainly by taking over part of ETH's coefficient (β_ETH falls from 0.96 to 0.80). With both in, neither is significant (t = 1.21 and 0.36). Out of sample the loans model is not significantly better than the TVL model (DM p = 0.359).
- **H3 (explaining past returns): weak.** ETH explains about 54% of weekly AAVE moves. Adding the six fundamentals raises adjusted R² by 0.4 points; joint Wald χ²(6) = 11.46, p = 0.075 (significant at 10%, not 5%).
- **Reading (slide 15, pre-registered):** this is the *no difference* outcome. AAVE trades like a higher-beta ETH, and whatever lending data say is priced within the week or is too small to detect in about 150 test weeks.

## Table 1. Summary statistics, weekly

| Variable | count | mean | std | min | 50% | max | AR(1) |
|---|---|---|---|---|---|---|---|
| AAVE return, week t+1 (target) (`target`) | 196 | 0.001198 | 0.1153 | -0.3591 | 0.0005832 | 0.3845 | -0.050 |
| AAVE return, week t (`r_aave`) | 196 | 0.001994 | 0.1139 | -0.3591 | 0.0005832 | 0.3845 | -0.058 |
| BTC return, week t (`r_btc`) | 196 | 0.006009 | 0.06118 | -0.1925 | 0.001233 | 0.2689 | 0.016 |
| ETH return, week t (`r_eth`) | 196 | 0.0015 | 0.08341 | -0.2526 | 0.001856 | 0.3424 | 0.029 |
| AAVE 4-week momentum (`mom4_aave`) | 196 | 0.01036 | 0.2174 | -0.4515 | -0.01428 | 0.7718 | 0.761 |
| AAVE realized volatility (28 days, annualized) (`vol4_aave`) | 196 | 0.8619 | 0.235 | 0.4369 | 0.82 | 1.495 | 0.807 |
| Loan growth, tokens (`loan_g`) | 196 | 0.007577 | 0.03882 | -0.346 | 0.009036 | 0.08076 | 0.210 |
| Change in utilization (`d_util`) | 196 | 0.0007511 | 0.008545 | -0.03626 | 0.0009473 | 0.03726 | 0.085 |
| Change in average borrow rate (`d_borrow_apr`) | 196 | 2.772e-05 | 0.008589 | -0.03502 | 7.746e-06 | 0.05175 | -0.287 |
| Revenue surprise (Δ weekly revenue / FDV) (`rev_surprise`) | 196 | -2.175e-06 | 0.0003068 | -0.002095 | 8.421e-06 | 0.001203 | -0.282 |
| GHO net minting / Aave loans (`gho_flow`) | 196 | 0.0001828 | 0.001075 | -0.006355 | 9.882e-05 | 0.00395 | 0.060 |
| Buyback period (dummy) (`buyback`) | 196 | 0.2704 | 0.4453 | 0 | 0 | 1 | 0.974 |
| stETH yield − WETH borrow rate (`steth_spread`) | 196 | 0.003606 | 0.005801 | -0.03043 | 0.003023 | 0.02335 | 0.764 |
| Change in 3-month T-bill (`d_tbill`) | 196 | -2.857e-05 | 0.0006026 | -0.0047 | 0 | 0.0021 | -0.020 |
| USDC supply APY − T-bill (`usdc_minus_tbill`) | 196 | 0.00353 | 0.02428 | -0.0322 | -0.0002708 | 0.09745 | 0.857 |
| Stablecoin supply growth (`stable_g`) | 196 | 0.003843 | 0.00927 | -0.01889 | 0.002857 | 0.03352 | 0.463 |
| Regulatory enforcement week (dummy) (`reg_enforcement`) | 196 | 0.0102 | 0.1008 | 0 | 0 | 1 | -0.010 |
| Regulatory clarity week (dummy) (`reg_clarity`) | 196 | 0.02041 | 0.1418 | 0 | 0 | 1 | -0.021 |
| Net supplied flows (supply growth, tokens) (`supply_g`) | 196 | 0.005631 | 0.03562 | -0.3788 | 0.008869 | 0.05627 | 0.198 |
| TVL growth, tokens (`tvl_tok_g`) | 196 | 0.004404 | 0.04047 | -0.4046 | 0.008427 | 0.08296 | 0.156 |
| TVL growth, dollars (DefiLlama) (`tvl_usd_g`) | 196 | 0.006528 | 0.07545 | -0.4331 | 0.008015 | 0.2079 | 0.023 |

Returns are log returns. Rates and spreads are annual fractions. Lending balances are token quantities valued at the previous week's prices (chain-linked), so a new chain entering does not count as growth.

## Table 2. Why we measure in tokens

| Measure | R² on ETH return |
|---|---|
| TVL growth, dollars (DefiLlama) | 0.645 |
| Loan growth, dollars (DefiLlama) | 0.647 |
| Supply growth, dollars (DefiLlama) | 0.689 |
| TVL growth, tokens | 0.001 |
| Loan growth, tokens | 0.085 |
| Net supplied flows (supply growth, tokens) | 0.011 |

Variance inflation: TVL growth in a model with ETH and all three dollar size measures has VIF 900 (TVL = supplied − borrowed, so the three are nearly an identity). The design we use, ETH + loan growth in tokens + revenue surprise, has a largest VIF of 1.12.

Correlation of weekly TVL and loan growth: 0.87 in dollars, 0.60 in tokens. In tokens the three size measures still move together (deposits fund loans), which is why each model holds one size measure.

**Collinearity of the model inputs.** Largest variance inflation factor in each feature set.

| Feature set | features | largest VIF | on |
|---|---|---|---|
| M1, forecast (market only) | 5 | 3.70 | ETH return, week t |
| M2, forecast (market + fundamentals) | 17 | 4.36 | ETH return, week t |
| L, forecast (M1 + loan growth) | 6 | 3.73 | ETH return, week t |
| T, forecast (M1 + TVL growth, tokens) | 6 | 3.71 | ETH return, week t |
| T$, forecast (M1 + TVL growth, dollars) | 6 | 4.61 | ETH return, week t |
| Same-week regression: ETH, BTC + six fundamentals | 8 | 2.78 | ETH return, week t |
| Same-week regression: ETH, BTC + loans + TVL (tokens) | 4 | 2.72 | ETH return, week t |
| M2 with deposit growth added (not used) | 18 | 2,120.53 | Loan growth, tokens |

Deposit growth is left out of every model: utilization is loans ÷ deposits, so the change in utilization is almost exactly a multiple of loan growth minus deposit growth.

## Table 3. Historical regressions (H2, H3)

r(AAVE, t) = α + β₁ r(ETH, t) + β₂ r(BTC, t) + γ g(t) + ε(t), same week, Newey-West standard errors (4 lags). γ per sd = effect on the weekly AAVE log return of a one-standard-deviation move in g.

| model | n | adj_R2 | d_adj_R2 | beta_eth | t_eth | beta_btc | t_btc | γ loans (per sd) | t γ loans | γ TVL tok (per sd) | t γ TVL tok | γ TVL $ (per sd) | t γ TVL $ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Baseline | 197 | 0.543 | 0.000 | 0.963 | 7.046 | 0.073 | 0.405 |  |  |  |  |  |  |
| L (loans, tokens) | 197 | 0.546 | 0.003 | 0.932 | 6.843 | 0.075 | 0.411 | 0.009 | 2.016 |  |  |  |  |
| T (TVL, tokens) | 197 | 0.544 | 0.001 | 0.966 | 7.068 | 0.073 | 0.402 |  |  | 0.006 | 1.843 |  |  |
| T$ (TVL, dollars) | 197 | 0.552 | 0.009 | 0.801 | 5.331 | 0.002 | 0.013 |  |  |  |  | 0.021 | 1.999 |
| L + T | 197 | 0.544 | 0.001 | 0.938 | 6.764 | 0.075 | 0.409 | 0.007 | 1.205 | 0.002 | 0.356 |  |  |
| H3 block | 197 | 0.547 | 0.004 | 0.911 | 6.556 | 0.120 | 0.656 | 0.012 | 1.549 |  |  |  |  |

H3 block = `loan_g`, `d_util`, `d_borrow_apr`, `rev_surprise`, `gho_flow`, `steth_spread`. Joint test that all six are zero: Wald χ²(6) = 11.46, p = 0.075.

| Feature | coef | per_sd | t | p |
|---|---|---|---|---|
| Loan growth, tokens | 0.300 | 0.012 | 1.549 | 0.121 |
| Change in utilization | -0.162 | -0.001 | -0.259 | 0.796 |
| Change in average borrow rate | -0.546 | -0.005 | -0.883 | 0.377 |
| Revenue surprise (Δ weekly revenue / FDV) | -24.434 | -0.007 | -1.704 | 0.088* |
| GHO net minting / Aave loans | -6.627 | -0.007 | -1.492 | 0.136 |
| stETH yield − WETH borrow rate | -1.301 | -0.008 | -0.918 | 0.359 |

## Table 4. Out-of-sample scores (H4)

149 test weeks. R²ₒₛ against the historical mean of the training window (Campbell-Thompson); above 0 beats it. PT p = Pesaran-Timmermann test that the forecast sign predicts the actual sign (blank when a model always forecasts the same sign).

| model | R2_oos | R2_oos_vs_zero | RMSE | MAE | hit_rate | PT_p | n |
|---|---|---|---|---|---|---|---|
| M0_zero | 1.57% | 0.00% | 0.1213 | 0.0948 | 51.7% |  | 149 |
| M0_mean | 0.00% | -1.59% | 0.1223 | 0.0957 | 48.3% |  | 149 |
| M1_ols | -10.49% | -12.25% | 0.1286 | 0.1004 | 49.7% | 0.532 | 149 |
| M1_ridge | -0.03% | -1.62% | 0.1223 | 0.0957 | 48.3% |  | 149 |
| M1_lasso | 0.00% | -1.59% | 0.1223 | 0.0957 | 48.3% |  | 149 |
| M2_ols | -44.29% | -46.58% | 0.1469 | 0.1120 | 45.0% | 0.878 | 149 |
| M2_ridge | -0.08% | -1.67% | 0.1224 | 0.0957 | 47.7% | 0.851 | 149 |
| M2_lasso | 0.00% | -1.59% | 0.1223 | 0.0957 | 48.3% |  | 149 |
| L_ols | -12.14% | -13.93% | 0.1295 | 0.1012 | 50.3% | 0.464 | 149 |
| T_ols | -12.61% | -14.41% | 0.1298 | 0.1014 | 46.3% | 0.807 | 149 |
| T_usd_ols | -11.44% | -13.21% | 0.1291 | 0.1008 | 47.7% | 0.715 | 149 |

M0 = historical mean (or zero). M1 = market data only: lagged AAVE, BTC and ETH returns, 4-week momentum, volatility. M2 = M1 plus every Aave and macro feature. L / T / T$ = M1 plus one size measure. Ridge and Lasso penalties are tuned by time-series cross-validation inside each training window.

Lasso dropped all 17 M2 features in all 12 folds: cross-validation inside every training window preferred the historical mean to any feature.

## Table 5. Forecast comparisons

One-sided p-values for the hypothesis that the first-named model forecasts better than the second. Diebold-Mariano with the Harvey-Leybourne-Newbold correction, as planned; because M2 nests M1, Clark-West (2007) is the correct test for those rows (DM is biased toward the smaller model when models are nested).

| comparison | DM | DM_p | CW | CW_p | note | n |
|---|---|---|---|---|---|---|
| M2 vs. M1 (ols) | -2.610 | 0.995 | -1.177 | 0.880 |  | 149 |
| M2 vs. M1 (ridge) | -1.037 | 0.849 | -1.020 | 0.846 |  | 149 |
| M2 vs. M1 (lasso) |  |  |  |  | identical forecasts | 149 |
| L vs. T (H2) | 0.361 | 0.359 |  |  |  | 149 |
| L vs. T$ (H2) | -0.672 | 0.749 |  |  |  | 149 |
| L vs. M1 | -2.364 | 0.990 | -2.199 | 0.986 |  | 149 |
| T vs. M1 | -2.134 | 0.983 | -1.766 | 0.961 |  | 149 |

![Figure 3](charts/f3_cumulative_sse_gap.png)

![R² by model](charts/f5_r2_oos_by_model.png)

## Table 6. Regime stability (R²ₒₛ by regime)

Bull/bear is set at each forecast origin from ETH's trailing 13-week return, so it uses no future data.

| regime | weeks | M1_ols | M2_ols | M2_ridge | M2_lasso |
|---|---|---|---|---|---|
| ETH down (13 wk) | 71 | -4.64% | -24.31% | -0.09% | 0.00% |
| ETH up (13 wk) | 78 | -15.26% | -60.55% | -0.07% | 0.00% |
| buybacks off | 96 | -12.95% | -48.76% | -0.08% | 0.00% |
| buybacks on | 53 | -3.77% | -32.07% | -0.06% | 0.00% |

## Table 7. Robustness (Section 7)

Each row changes one choice. R²ₒₛ against the historical mean; CW p is Clark-West for M2 vs. M1 with Ridge.

| check | weeks | R2_M1_ols | R2_M2_ols | R2_M2_ridge | CW_p_ridge |
|---|---|---|---|---|---|
| Main: 1-week horizon, expanding window | 149 | -10.49% | -44.29% | -0.08% | 0.846 |
| 4-week horizon | 146 | -20.42% | -79.85% | -13.03% | 0.950 |
| Rolling 52-week window | 149 | -23.35% | -157.90% | -5.32% | 0.899 |
| Features winsorized at 1% / 99% (training quantiles) | 149 | -10.80% | -27.00% | -0.05% | 0.693 |
| Drop the rsETH crash weeks (Apr 2026) from training and testing | 145 | -10.59% | -42.96% | -0.07% | 0.817 |

**Daily revenue-surprise check.** AAVE's log return over the 1 or 3 days after a revenue day, on that day's revenue surprise (scaled by FDV, standardized), with ETH and BTC returns over the same window as controls; HAC standard errors. Harré et al. find most of the price response within 3 days.

| horizon_days | n_days | AAVE return per 1 sd surprise | t | p |
|---|---|---|---|---|
| 1 | 1372 | 0.12% | 1.412 | 0.158 |
| 3 | 1371 | 0.03% | 0.286 | 0.775 |

## Next-week forecast (slide 13's implied price)

Fitted on all 196 weeks with a realized return; origin 15 Nov 2026, AAVE $100.44. P̂ = P · exp(r̂). Shown to illustrate the method, not as a trading signal: Table 4 says these forecasts carry no skill.

| model | forecast_log_return | implied_price |
|---|---|---|
| M0_mean | 0.12% | $100.56 |
| M1_ols | -0.61% | $99.83 |
| M2_ridge | 0.09% | $100.53 |
| M2_lasso | 0.12% | $100.56 |

## Notes and limits

- Liquidations are not in the feature set: they need the Aave subgraphs (Graph API key), and `data/raw/` is not in this checkout.
- Which pools define utilization and rates is still open with the professor. Here: utilization over every pool in the panel; the borrow rate is the borrow-weighted average across all pools except GHO; the USDC rate is Ethereum Core.
- Revenue is DefiLlama's protocol revenue (all chains), not our pool estimate, because it starts earlier and includes non-interest fees.
- The regulatory dummies have 2 enforcement and 4 clarity weeks in the sample; they cannot carry much weight.
- Families: market: r_aave, r_btc, r_eth, mom4_aave, vol4_aave; lending: loan_g, d_util, d_borrow_apr; revenue: rev_surprise, gho_flow, buyback; leverage: steth_spread; macro: d_tbill, usdc_minus_tbill, stable_g, reg_enforcement, reg_clarity.
