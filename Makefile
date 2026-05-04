UV ?= uv
DOCKER_COMPOSE ?= docker compose --env-file backend/.env

.PHONY: help setup backend-sync backend-lock frontend-install hooks dev dev-backend dev-frontend migrate migrate-backend seed-retell-mock-data test-backend lint-backend format-backend type-backend check-backend check-frontend check docker-build docker-start docker-stop docker-logs docker-clean

help:
	@echo "Available targets:"
	@echo "  setup             Install backend/frontend dependencies"
	@echo "  backend-sync      Create/sync backend .venv with uv"
	@echo "  backend-lock      Update backend uv.lock"
	@echo "  run               Run backend and frontend locally"
	@echo "  migrate           Run backend database migrations"
	@echo "  seed-retell-mock-data  Seed reproducible Retell mock customer data"
	@echo "  check             Run backend and frontend checks"
	@echo "  docker-build      Build local Docker images"
	@echo "  docker-start      Start local Docker Compose stack"
	@echo "  docker-stop       Stop local Docker Compose stack"

setup: backend-sync frontend-install

backend-sync:
	cd backend && $(UV) sync

backend-lock:
	cd backend && $(UV) lock

frontend-install:
	cd frontend && npm install

hooks:
	cd backend && $(UV) run pre-commit install --config ../.pre-commit-config.yaml

run:
	@trap 'kill 0' SIGINT; \
	(cd backend && $(UV) run uvicorn main:app --reload --port 8000) & \
	(cd frontend && npm run dev) & \
	wait

run-backend:
	cd backend && $(UV) run uvicorn main:app --reload --port 8000

run-frontend:
	cd frontend && npm run dev

migrate: migrate-backend

migrate-backend:
	cd backend && $(UV) run alembic upgrade head

seed-retell-mock-data:
	cd backend && $(UV) run python scripts/seed_retell_mock_data.py

test-backend:
	cd backend && $(UV) run pytest

lint-backend:
	cd backend && $(UV) run ruff check .

format-backend:
	cd backend && $(UV) run ruff format .

type-backend:
	cd backend && $(UV) run mypy --config-file pyproject.toml src

check-backend:
	cd backend && $(UV) run ruff check .
	cd backend && $(UV) run ruff format --check .
	cd backend && $(UV) run mypy --config-file pyproject.toml src
	cd backend && $(UV) run pytest

check-frontend:
	cd frontend && npm run lint
	cd frontend && npm run build

check: check-backend check-frontend

docker-build:
	$(DOCKER_COMPOSE) build

docker-start:
	$(DOCKER_COMPOSE) up --build

docker-stop:
	$(DOCKER_COMPOSE) down

docker-logs:
	$(DOCKER_COMPOSE) logs -f

docker-clean:
	$(DOCKER_COMPOSE) down --volumes --remove-orphans
