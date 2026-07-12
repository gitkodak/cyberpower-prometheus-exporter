.PHONY: all format lint test docs check clean docker-build compose-config compose-up compose-down compose-logs

IMAGE ?= cyberpower-prometheus-exporter:local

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

docker-build:
	docker build --tag $(IMAGE) .

compose-config:
	docker compose config

compose-up:
	docker compose up --build --detach

compose-down:
	docker compose down

compose-logs:
	docker compose logs --follow cyberpower-prometheus-exporter

clean:
	rm -rf \
		.pytest_cache \
		.ruff_cache \
		build \
		dist \
		*.egg-info \
		cyberpower_prometheus_exporter/__pycache__ \
		tests/__pycache__
