# Aave Fundamentals and AAVE Token Value: Paper Outline

Draft as of 24 Nov 2026. Exported from the team's working doc; edit here or there, but keep the two in step.

## How to use this outline

The paper follows the same three-part story as the presentation: how Aave makes money, the data we built to measure it, and whether lending data predict AAVE returns. Each section below lists what goes in it and which slides or files it builds on, so most of the first draft can be lifted from work that already exists.

| Section | Drafts it | Builds on |
| --- | --- | --- |
| 1 Introduction | All three, final pass together | Slides 2 and 8 |
| 2 Background | Fundamentals author (Candice or Yiting) | Slides 3–7 |
| 3 Related literature | Forecasting author (Candice or Yiting) | Research outline and Part 3 sources |
| 4 Data | Abhinav | Slides 9–12, reports/coverage.md, reports/data_dictionary.md |
| 5 Methodology | Forecasting author, with Abhinav on feature construction | Slides 11, 13–15 |
| 6 Results | Whoever runs the models | Not built yet |
| 7–9 Robustness, discussion, conclusion | All three | Slide 15 |

Conventions: dates in UTC, money in USD, and every pool-level revenue figure called an estimate. Replace "Candice or Yiting" with the right name in each row.

## Title, abstract and research question

Working title: **Does Aave's Lending Business Explain and Predict AAVE Token Returns?**

Abstract (write last, about 150 words): the question, the dataset (454 pools on 21 chains, daily since December 2020), the method (historical regressions and walk-forward forecasts against a market-only benchmark), the main result, and the one caveat that matters most.

Research question: do Aave's lending fundamentals, and loans outstanding in particular, carry information about AAVE returns beyond what BTC and ETH explain?

Hypotheses:

- **H2, loans vs. TVL:** loan growth carries more information about AAVE returns than TVL growth, after BTC and ETH controls.
- **H3, explaining past returns:** Aave's lending fundamentals explain past AAVE returns beyond BTC and ETH.
- **H4, forecasting:** last week's lending data improve next-week forecasts over naive and market-only models.

Together, H2 to H4 are the pricing model. If the team accepts Candice's proposal below, H1 (Ethereum earns most revenue) becomes a descriptive finding and H5 (borrow-and-stake) a worked example.

## Proposed scope cuts (Candice, for team decision)

Candice proposed cutting the scope from five hypotheses and five research questions to the three above. Section numbers in the middle column refer to the research outline.

| Item | Proposal | Where it stands now |
| --- | --- | --- |
| H1, Ethereum earns most revenue | Descriptive finding, no hypothesis label | Already settled by the revenue-by-chain table: Ethereum 82.5% of reported revenue, 81% of our estimate |
| H5, borrow-and-stake | Worked example: historical spread plus capacity ΔB at 2–3 dates; drop the formal test of how fast the spread closes (§6.3) | Not on any slide yet. Spread is buildable: stETH yield from DefiLlama (from May 2022) and the WETH borrow rate from the pool panel. ΔB needs its definition from the outline |
| Native BTC (§2.4) | One paragraph, no data collection | Slide 7 already covers it without data |
| Relative valuation (§7.2) | One peer-multiples table, or cut | No slide. Market cap is not in the pipeline yet |
| RQ5 | Merge into §2.5 and §7.1 | Not on any slide |
| M3 tree models | Drop | Still on slide 13 and in its notes |
| Daily main model | Drop; keep daily only as the revenue-surprise robustness check | Slide 15 already lists daily only as robustness |

## 1 Introduction

The introduction should make one claim early: Aave is a lending business with real cash flows, so its token is a natural test of whether DeFi fundamentals matter for prices. Aim for about one page.

1. Motivation: Aave's scale (about $27B supplied and $11.6B in loans on 14 Nov 2026) and the open question of whether token prices reflect protocol activity or just crypto market moves.
2. Why loans, not TVL: borrowers pay the interest, so loans outstanding should track income more closely than deposits. This is our professor's emphasis and the core of H2.
3. What we do: build a daily pool-level dataset, test loans against TVL historically, then test whether lending data forecast next-week returns.
4. Contributions, in plain terms:
   - A public, reproducible dataset of every Aave pool across versions and chains.
   - A pool-level revenue estimate that public dashboards do not provide.
   - Evidence on whether lending activity adds information beyond BTC and ETH.
5. Preview of results: one or two sentences, written once Section 6 exists.
6. Roadmap sentence for the rest of the paper.

## 2 Background: how Aave makes money

This section explains the money trail from a borrower's interest payment to a possible AAVE purchase, so a reader without DeFi background can follow the tests. Two to three pages.

1. **Lending mechanics:** suppliers deposit, borrowers pay a variable rate set by utilization, and the reserve factor is Aave's cut of that interest.
2. **Rates matter as much as size:** the slide 4 example, where WETH has 68% more loans than USDC but earns the same, because ETH borrowers pay about 2% and stablecoin borrowers about 5%.
3. **Versions and markets:** v2 winding down, v3 on 21 chains with separate markets on Ethereum, and V4's hubs and spokes since March 2026.
4. **Where revenue comes from:** Ethereum is 82.5% of revenue; Plasma is second despite launching in September 2025.
5. **Fees vs. revenue:** fees are everything borrowers pay; revenue is what the treasury keeps (13.2% over the last 30 days). Include DefiLlama's definitions, since the paper uses both.
6. **From revenue to the token:** governance, the buyback program (first purchases 9 Apr 2025, paused from 19 Apr 2026 after the rsETH exploit), and why value capture is a policy choice.
7. **Looking ahead:** the Babylon native-BTC proposal (Snapshot vote passed 9 Nov 2026, 85% AAVE / 15% BABY purchases), kept short since it is not live.

## 3 Related literature

One to two pages placing us in three conversations. The sources below are the ones already cited in the Part 3 slides; check each against the research outline before citing.

| Strand | What it says | Our sources |
| --- | --- | --- |
| DeFi token valuation | Protocol revenue changes help predict DeFi token returns | Harré et al. |
| DeFi lending and traditional rates | The gap between DeFi deposit rates and T-bill yields drives deposit flows | Cornelli et al. (2024); Ahmed & Aldasoro (2026) |
| Regulation and crypto prices | Lending tokens were largely insulated from regulatory news; effects show up mostly in volatility | Hoang (2026) |
| Return predictability | Out-of-sample R² against the historical mean is the standard test, and small positive values matter | Campbell & Thompson (2008) |

Close with one sentence on the gap we fill: pool-level lending data across every Aave chain and version. Confirm no published study already does this before claiming it.

## 4 Data

The dataset covers 454 Aave pools on 21 chains across v2, v3 and V4, daily from December 2020 to November 2026, and its v3 totals match DefiLlama within 1%. Three to four pages, mostly drafted from reports/coverage.md and reports/data_dictionary.md.

1. **Sources:** DefiLlama (protocol totals, fees, revenue), 18 Aave subgraphs on The Graph (pool history), Aave's v3 and V4 APIs (newest chains and V4), Coinbase (prices).
2. **Construction:** one snapshot per day at 00:00 UTC; each pool read at the block nearest that time; daily average rates from the on-chain interest index; no forward filling, every gap logged.
3. **Coverage:** a table of version, chain, source and start date (from the data dictionary). Note that five smaller chains only have pool rates from November 2025 and V4 only from May 2026.
4. **Validation:** v3 within 0.2% (supplied) and 0.8% (borrowed) of DefiLlama on 15 Nov 2026; the 14 Nov snapshot reproduces exactly; 15 automated tests.
5. **Revenue estimate:** daily loans × that day's borrow rate × reserve factor. State what it leaves out (liquidations, flash loans, GHO, partner fees), so it totals $62.1M against about $87M reported.
6. **Descriptive facts:** the top 15 pools by estimated revenue, the chain split (Ethereum 81%) and asset split (stablecoins 67%, ETH 32%, BTC under 1%).
7. **Known issues:** DefiLlama understates Plasma supply, subgraph oracle prices are unreliable (DefiLlama prices used instead), and the X Layer subgraph keeps no history.

Figures to reuse: the pool ranking (slide 10) and supplied vs. borrowed by chain (reports/charts).

## 5 Methodology

We run two tests on the same weekly panel: historical regressions for H2 and H3, and walk-forward forecasts for H4. Two to three pages.

### 5.1 Weekly panel and features

- Weeks end Sunday 00:00 UTC. A feature for week t uses only data observable by that cutoff.
- Lending balances are measured in tokens, not dollars. In dollars, ETH alone explains 65–69% of weekly moves in TVL, deposits and loans; in tokens, 9%. This is the slide 11 evidence and the reason for the design.
- One size measure per model. TVL, deposits and loans overlap almost completely (TVL's variance inflation factor is 933 with all of them in one model).
- ETH and BTC returns are controls in every model.

### 5.2 Looking back: explaining past returns (H3) and loans vs. TVL (H2)

Two regressions that differ only in the size measure:

```latex
r^{AAVE}_t = \alpha + \beta_1 r^{ETH}_t + \beta_2 r^{BTC}_t + \gamma\, g_t + \varepsilon_t
```

where g is loan growth in tokens (model L) or TVL growth (model T). Compare the size and significance of γ and the gain in R² over a BTC and ETH baseline. Use Newey-West standard errors.

### 5.3 Looking ahead: forecasting (H4)

- Target: next week's AAVE log return.
- Model ladder: M0 naive, M1 market only, M2 market plus Aave data (OLS, Ridge, Lasso). M3 tree models dropped if the team accepts the cut.
- Expanding-window walk-forward: train on 2023, test the next quarter, roll forward (about 11 folds).
- Scores: out-of-sample R² against the historical mean, RMSE and MAE, directional accuracy, and stability across market regimes.
- Diebold-Mariano tests for M2 vs. M1 and for the loans model vs. the TVL model.

Weekly is the main frequency; daily appears only as the revenue-surprise robustness check. Still to settle with the professor: which pools define utilization and rates.

## 6 Results

No results exist yet. This section lists the exhibits we plan, in the order they answer the questions; fill each once the weekly panel and models are built.

| # | Exhibit | Answers | Status |
| --- | --- | --- | --- |
| Table 1 | Summary statistics of weekly returns and lending variables | What the data look like | Data ready |
| Table 2 | Correlations, and variance inflation factors in dollars vs. tokens | Why we measure in tokens | Exploratory version on slide 11 |
| Table 3 | Historical regressions: model L vs. model T | H2, H3 | Not run |
| Table 4 | Out-of-sample scores for M0–M3 | H4 | Not run |
| Table 5 | Diebold-Mariano tests: M2 vs. M1, loans vs. TVL | H2, H4 | Not run |
| Figure 1 | Supplied and borrowed by chain over time | Context | Done |
| Figure 2 | Top 15 pools by estimated revenue | Where revenue comes from | Done |
| Figure 3 | Cumulative out-of-sample squared-error gap, M2 vs. M1 | When fundamentals help | Not run |

Write this section to the pre-registered reading on slide 15: fundamentals win, no difference, or fundamentals do worse.

## 7 Robustness checks

Each check changes one choice and asks whether the conclusion survives. Taken from slide 15.

- **Measurement:** dollars vs. tokens; which pools define rates; with and without small chains.
- **Specification:** weekly vs. daily; one-week vs. four-week horizon; one to four lags.
- **Regimes and events:** up vs. down markets; buybacks on vs. off (Apr 2025 to Apr 2026); regulatory enforcement vs. clarity events.
- **Outliers:** winsorize at 1% and 99%; drop crash weeks; rolling instead of expanding window.

## 8 Discussion and limitations

- **Predictive, not causal:** ETH moves both collateral values and borrowing, so we claim information content, not cause.
- **Short sample:** about 200 weeks, so overfitting is the main risk; features are fixed in advance and every model is reported.
- **Structural breaks:** V4's launch, the buyback pause and the rsETH exploit.
- **Data gaps:** shorter rate history on five chains; seven planned features still have no source.
- **Estimated revenue:** pool-level revenue is our estimate and covers lending interest only.
- **Value capture:** governance decides how much revenue reaches holders, and that can change.

## 9 Conclusion

Half a page: answer the research question in one sentence, state what it means for valuing DeFi tokens, and name the one or two next steps (for example Babylon's native BTC once it is live).

## Appendices and references

- **Appendix A, data dictionary:** every column with its unit and source (reports/data_dictionary.md).
- **Appendix B, source coverage:** what each source provides, tested (reports/coverage.md).
- **Appendix C, events:** dated events with primary sources (data/reference/events.csv).
- **Appendix D, data quality:** gaps found and how each was handled (reports/data_quality.md).
- **Appendix E, reproducibility:** repository link and the three commands that rebuild everything.
- **References:** the papers in Section 3, the Aave docs and governance posts behind Sections 2 and 4, and DefiLlama's methodology pages.

## Open questions

- [ ] Required length, format and citation style for the paper?
- [ ] Does the team accept Candice's scope cuts?
- [ ] Which pools define utilization and rates?
- [ ] Is our revenue estimate acceptable as a variable, or only as description?
- [ ] Who builds the weekly panel and runs the models, and by when?
- [ ] Should the professor get repository access so the reproducibility appendix works?
