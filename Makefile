SHELL := /bin/bash
-include .env
export
PY := .venv/bin/python
PT := .venv/bin/pytest
export PYTHONPATH := src
MODE ?= minimal
COMPOSE := docker compose
.PHONY: doctor bootstrap up seed ingest smoke test integration iceberg replay report down reset lint check export suite
doctor:
	python3 scripts/doctor.py
bootstrap:
	python3 scripts/bootstrap.py
	uv sync --frozen --group spark
	$(PY) scripts/jars.py
up:
	$(COMPOSE) up -d --build --wait --wait-timeout 240
seed:
	$(PY) -m lakehouse_lab.cli seed
ingest:
	$(PY) -m lakehouse_lab.cli ingest
replay:
	$(PY) -m lakehouse_lab.cli replay
export:
	$(PY) -m lakehouse_lab.cli export
smoke:
	LAB_BACKEND=mysql-minio $(PT) -m smoke tests/test_e2e.py --alluredir=artifacts/allure-results
test:
	$(PT) -m unit --cov=lakehouse_lab --cov-report=term-missing --junitxml=artifacts/unit.xml --alluredir=artifacts/allure-results
iceberg:
	LAB_BACKEND=files $(PT) -m iceberg --alluredir=artifacts/allure-results
integration: seed ingest smoke
	LAB_BACKEND=mysql-minio $(PT) tests/test_iceberg.py tests/test_transactions.py tests/test_e2e.py --alluredir=artifacts/allure-results --junitxml=artifacts/integration.xml
report:
	allure generate artifacts/allure-results --clean -o artifacts/allure-report
lint:
	.venv/bin/ruff check src scripts tests
	.venv/bin/ruff format --check src scripts tests
	.venv/bin/mypy src scripts
down:
	$(COMPOSE) down
reset:
	$(COMPOSE) down --volumes
