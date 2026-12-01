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
	$(PY) scripts/report.py
lint:
	.venv/bin/ruff check src scripts tests
	.venv/bin/ruff format --check src scripts tests
	.venv/bin/mypy src scripts
down:
	$(COMPOSE) down
reset:
	$(COMPOSE) down --volumes

quality:
	$(PY) -m lakehouse_lab.cli quality
ai:
	$(PY) -m lakehouse_lab.ai_eval
benchmark:
	$(PY) -m lakehouse_lab.benchmark --backend mysql-minio --rows $(or $(LAB_SIZE),1000) --rounds $(or $(ROUNDS),3) --workers $(or $(WORKERS),2)
chaos:
	$(PY) scripts/chaos.py mysql
	$(PY) scripts/chaos.py minio
suite:
	@case "$(MODE)" in minimal) $(MAKE) integration ;; extended) $(MAKE) integration paimon ai benchmark ;; full) $(MAKE) integration paimon ai benchmark chaos ;; *) echo "MODE must be minimal, extended or full" >&2; exit 2 ;; esac

paimon:
	$(PY) scripts/jars.py --paimon
	$(PT) tests/test_paimon.py --alluredir=artifacts/allure-results

diagnostics:
	$(PY) scripts/diagnostics.py
audit:
	mkdir -p artifacts
	uv export --frozen --all-groups --no-emit-project --no-hashes --output-file artifacts/audit-requirements.txt >/dev/null
	uvx --from pip-audit==2.9.0 pip-audit --no-deps --disable-pip -r artifacts/audit-requirements.txt -f json -o artifacts/dependency-audit.json
	uvx --from bandit==1.8.6 bandit -r src scripts -lll -f json -o artifacts/security-scan.json

.PHONY: api api-test doris kyuubi
api:
	$(PY) -m uvicorn lakehouse_lab.api:app_factory --factory --host 127.0.0.1 --port 18080
api-test:
	LAB_BACKEND=mysql-minio $(PT) tests/test_api_live.py --junitxml=artifacts/api-live.xml --alluredir=artifacts/allure-results
doris:
	$(COMPOSE) --profile doris up -d --wait --wait-timeout 300 doris
	LAB_BACKEND=mysql-minio LAB_ARTIFACTS=artifacts/doris $(PT) tests/test_doris.py --junitxml=artifacts/doris/junit.xml --alluredir=artifacts/allure-results
kyuubi:
	$(PY) scripts/jars.py --kyuubi
	$(COMPOSE) --profile kyuubi up -d --build --wait --wait-timeout 300 kyuubi
	LAB_BACKEND=mysql-minio LAB_ARTIFACTS=artifacts/kyuubi $(PT) tests/test_kyuubi.py --junitxml=artifacts/kyuubi/junit.xml --alluredir=artifacts/allure-results

.PHONY: distributed
distributed:
	mkdir -p artifacts/distributed
	$(COMPOSE) --profile distributed up -d spark-master spark-worker-a spark-worker-b
	LAB_BACKEND=standalone LAB_ARTIFACTS=artifacts/distributed $(PT) tests/test_distributed.py --junitxml=artifacts/distributed/junit.xml --alluredir=artifacts/allure-results

.PHONY: live-cdc manifest
live-cdc:
	LAB_BACKEND=mysql-minio $(PT) tests/test_live_cdc.py --junitxml=artifacts/live-cdc.xml --alluredir=artifacts/allure-results
manifest:
	$(PY) -m lakehouse_lab.cli manifest

.PHONY: capacity
capacity:
	$(PY) -m lakehouse_lab.capacity

.PHONY: governance
governance:
	$(COMPOSE) --profile governance up -d gravitino
	LAB_ARTIFACTS=artifacts/governance $(PT) tests/test_governance.py --junitxml=artifacts/governance/junit.xml --alluredir=artifacts/allure-results

.PHONY: ai-observed ai-real ai-local
ai-observed:
	$(PY) -m lakehouse_lab.ai_provider
ai-real:
	$(PY) -m lakehouse_lab.ai_provider --real
ai-local:
	bash scripts/local-ai.sh
