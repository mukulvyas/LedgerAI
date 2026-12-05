.PHONY: help check-brand lint typecheck test test-unit test-property test-mcp test-integration test-security backend-dev frontend-dev seed headless eval docker-up

help:
	@echo "LedgerAI targets: check-brand, lint, typecheck, test, backend-dev, frontend-dev, seed, headless, eval"

check-brand:
	./scripts/check_brand.sh

lint:
	cd backend && ruff check src mcp_server tests

typecheck:
	cd backend && mypy src/ledgerai/domain src/ledgerai/guardrails

test:
	cd backend && pytest

test-unit:
	cd backend && pytest tests/unit

test-property:
	cd backend && pytest tests/property

test-security:
	cd backend && pytest tests/security

test-mcp:
	cd backend && pytest tests/mcp

test-integration:
	cd backend && pytest tests/integration

backend-dev:
	cd backend && uvicorn ledgerai.main:app --reload --host 0.0.0.0 --port 8000

frontend-dev:
	cd frontend && npm run dev

seed:
	cd backend && python3 scripts/seed_demo.py

headless:
	cd backend && python3 scripts/run_headless_session.py

eval:
	python3 -m evals.runner.run_evals

docker-up:
	docker compose up --build
