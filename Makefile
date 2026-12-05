# AlgoLab developer commands. Run `make help` for the list.
SHELL := /bin/bash
.DEFAULT_GOAL := help

API_DIR := services/api
VENV := $(API_DIR)/.venv/bin
# export variables from the repository-root .env (if present) into each recipe
LOAD_ENV := set -a; [ -f .env ] && . ./.env; set +a;
TEST_DATABASE_URL ?= postgresql+psycopg://algolab:algolab@localhost:5544/algolab_test

.PHONY: help setup infra migrate seed dev-api dev-worker dev-scheduler dev-web up down logs ps \
        test test-api test-web test-e2e test-network lint format build-web api-types demo-data clean

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}'

setup: ## Install Python (uv) and Node dependencies and the Playwright browser
	cd $(API_DIR) && uv sync
	npm ci
	npm run install-browsers -w @algolab/e2e

infra: ## Start Postgres (5544) and Redis (6390) in Docker
	docker compose up -d postgres redis

migrate: ## Apply database migrations and seed reference + DEMO data (idempotent)
	$(LOAD_ENV) cd $(API_DIR) && .venv/bin/alembic upgrade head && .venv/bin/python -m algolab.cli seed

seed: ## Seed reference data and demo datasets only
	$(LOAD_ENV) cd $(API_DIR) && .venv/bin/python -m algolab.cli seed

dev-api: ## Run the API with auto-reload on http://localhost:8000 (docs: /api/v1/docs)
	$(LOAD_ENV) cd $(API_DIR) && .venv/bin/uvicorn algolab.api.app:app --reload --port 8000 --proxy-headers

dev-worker: ## Run one Celery worker consuming every queue (backtests, paper, marketdata, default)
	$(LOAD_ENV) cd $(API_DIR) && .venv/bin/celery -A algolab.worker.celery_app worker -Q backtests,paper,marketdata,default -c 3 --loglevel INFO

dev-scheduler: ## Run Celery beat (paper ticks, provider status, snapshots, cleanup)
	$(LOAD_ENV) cd $(API_DIR) && .venv/bin/celery -A algolab.worker.celery_app beat --loglevel INFO --schedule /tmp/algolab-celerybeat-schedule

dev-web: ## Run the Next.js dev server on http://localhost:3100
	$(LOAD_ENV) npm run dev -w @algolab/web

up: ## Build and start the full stack in Docker (http://localhost:3100)
	docker compose up -d --build

down: ## Stop the Docker stack (data volumes are kept)
	docker compose down

logs: ## Follow logs of the Docker stack
	docker compose logs -f --tail=100

ps: ## Show Docker stack status
	docker compose ps -a

test: test-api test-web ## Run backend and frontend test suites

test-api: ## Backend unit + integration tests (needs `make infra`)
	cd $(API_DIR) && TEST_DATABASE_URL=$(TEST_DATABASE_URL) .venv/bin/pytest tests --cov=algolab --cov-report=term-missing:skip-covered

test-network: ## Opt-in checks against the real Coinbase (and Alpaca, if keys are set) APIs
	$(LOAD_ENV) cd $(API_DIR) && ALGOLAB_RUN_NETWORK_TESTS=1 ALGOLAB_NETWORK_ALPACA_KEY_ID="$$ALPACA_API_KEY_ID" \
		ALGOLAB_NETWORK_ALPACA_SECRET_KEY="$$ALPACA_API_SECRET_KEY" .venv/bin/pytest tests/network -v

test-web: ## Frontend unit/component tests (Vitest)
	npm run test -w @algolab/web

test-e2e: ## Playwright end-to-end tests against a running stack (E2E_BASE_URL, default :3100)
	npm run test -w @algolab/e2e

lint: ## Ruff, strict mypy, ESLint and TypeScript checks
	cd $(API_DIR) && .venv/bin/ruff check src tests && .venv/bin/ruff format --check src tests && .venv/bin/mypy src
	npm run lint -w @algolab/web
	npm run typecheck -w @algolab/web

format: ## Auto-format backend code
	cd $(API_DIR) && .venv/bin/ruff format src tests && .venv/bin/ruff check --fix src tests

build-web: ## Production build of the web app
	npm run build -w @algolab/web

api-types: ## Regenerate TypeScript API types from the OpenAPI schema
	npm run generate:api-types

demo-data: ## Regenerate the synthetic DEMO DATA fixtures (publish changes as a new version!)
	cd $(API_DIR) && .venv/bin/python -m algolab.cli generate-demo-data

clean: ## Remove build and test artifacts
	rm -rf apps/web/.next tests/e2e/test-results tests/e2e/playwright-report $(API_DIR)/.pytest_cache $(API_DIR)/htmlcov
