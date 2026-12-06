.PHONY: install run test test-unit lint db-upgrade db-revision docker-up docker-down

install:
	uv sync

run:
	uv run uvicorn bondiq.main:app --reload --host 0.0.0.0 --port 8000

test:
	uv run pytest

test-unit:
	uv run pytest -m "not integration"

lint:
	uv run ruff check src tests

db-upgrade:
	uv run alembic upgrade head

db-revision:
	uv run alembic revision --autogenerate -m "$(MSG)"

docker-up:
	docker compose up --build -d

docker-down:
	docker compose down
