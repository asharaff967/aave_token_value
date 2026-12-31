# Aave data pipeline

Daily time series for Aave: every pool on every chain and version, protocol totals per chain, fees and revenue, and AAVE, BTC and ETH prices. Built for a class research project on Aave and the AAVE token.

## Setup

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
```

Put a free Graph API key in `.env` as `THEGRAPH_API_KEY` (create one at https://thegraph.com/studio/apikeys/). Nothing else needs a key.

## Build

```
make build
```

This rebuilds every file in `data/processed/`, every chart and every report from the cached raw responses in `data/raw/`. It makes no network calls.

`data/raw/` is not in git. On a fresh clone, download it first:

```
make fetch      # downloads anything not cached yet (a few hours the first time; keep the laptop plugged in and awake)
make build
make test
```

`make refresh` downloads everything again, ignoring the cache. Use it to pull new days.

## Where things are

| Path | Contents |
|---|---|
| `data/processed/pool_panel.parquet` | One row per date, chain, version, market, asset |
| `data/processed/chain_daily.parquet` | Per-chain totals with DefiLlama fees and revenue alongside |
| `data/processed/daily_prices.parquet` | AAVE, BTC, ETH at 00:00 UTC |
| `data/reference/events.csv` | Dated events with sources |
| `reports/overview.md` | Charts and the top pools by estimated revenue |
| `reports/data_dictionary.md` | Every column: definition, unit, source |
| `reports/coverage.md` | What each data source provides, tested |
| `reports/data_quality.md` | Every gap found. Nothing is forward filled |
| `reports/meeting_summary.md` | Phase 2 summary for the team meeting |
| `reports/forecasting.md` | Weekly panel, H2/H3 historical regressions, H4 walk-forward forecasts, robustness (`make models`) |
| `src/aave_pipeline/forecast/` | Weekly panel (`weekly.py`), models (`models.py`), test statistics (`stats.py`), report (`report.py`) |
| `reports/h5_borrow_and_stake.md` | H5 worked example: stETH vs. WETH spread and capacity ΔB on three dates (`make h5`) |
| `src/aave_pipeline/fetch/` | One module per source. Raw responses are saved with their pull time |
| `src/aave_pipeline/transform/` | Cleaning only. Reads `data/raw/`, no network |
| `src/aave_pipeline/build.py` | Runs the transforms, charts and reports |
| `literature_review/README.md` | Links to the papers we read |

CSV copies of the three main tables are written next to the parquet files. `pool_panel.csv` is too large for GitHub and is not committed; `make build` recreates it.

## Conventions

- All timestamps are UTC, daily, at a 00:00 cutoff. Stocks dated D are the state at D 00:00. Flows and average rates dated D cover the day starting at D 00:00.
- Revenue per pool is an estimate (borrowed × average borrow rate × reserve factor) and is labeled as such everywhere.

## Weekly panel and forecasting models (Phase 4)

```
make models
```

Reads `data/processed/` (run `make build` first on a fresh clone) plus three small public series, downloaded once and cached in `data/raw/`: the 3-month T-bill (FRED `DTB3`) and total and GHO stablecoin supply (DefiLlama). Writes `data/processed/weekly_panel.csv`, the `forecast_*.csv` and `historical_regressions.csv` results, `reports/forecasting.md` and `reports/charts/f3_cumulative_sse_gap.png`.

Weeks end Sunday 00:00 UTC. A row dated S uses stocks dated up to S and flows dated up to S − 1 day; `tests/test_forecast.py` checks this by changing every input after the cutoff and confirming the features do not move. Regulatory event dates are in `data/reference/regulatory_events.csv`.
