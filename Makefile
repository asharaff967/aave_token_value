PY := PYTHONPATH=src .venv/bin/python

.PHONY: fetch refresh build h5 models test

# Download raw data. Cached responses are reused.
fetch:
	$(PY) -m aave_pipeline.fetch_all

# Download everything again, ignoring the cache.
refresh:
	$(PY) -m aave_pipeline.fetch_all --refresh

# Rebuild all processed data, charts and reports from data/raw. No network.
build:
	$(PY) -m aave_pipeline.build

# H5 borrow-and-stake worked example only (fetches its few inputs if not cached).
h5:
	$(PY) -m aave_pipeline.h5

# Weekly panel, H2/H3 regressions, H4 walk-forward forecasts, robustness (reads data/processed).
models:
	$(PY) -m aave_pipeline.forecast

test:
	$(PY) -m pytest -q
