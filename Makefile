PY := PYTHONPATH=src .venv/bin/python

.PHONY: fetch refresh build test

# Download raw data. Cached responses are reused.
fetch:
	$(PY) -m aave_pipeline.fetch_all

# Download everything again, ignoring the cache.
refresh:
	$(PY) -m aave_pipeline.fetch_all --refresh

# Rebuild all processed data, charts and reports from data/raw. No network.
build:
	$(PY) -m aave_pipeline.build

test:
	$(PY) -m pytest -q
