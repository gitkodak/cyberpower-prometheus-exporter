.PHONY: all format lint test docs check clean

all: format lint test docs

format:
	ruff format .

lint:
	ruff check .

test:
	pytest

docs:
	python scripts/generate_metrics_docs.py

check:
	ruff format --check .
	ruff check .
	pytest
	python scripts/generate_metrics_docs.py
	git diff --exit-code -- docs/metrics.md

clean:
	rm -rf \
		.pytest_cache \
		.ruff_cache \
		build \
		dist \
		*.egg-info \
		cyberpower_prometheus_exporter/__pycache__ \
		tests/__pycache__
