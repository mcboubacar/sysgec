.PHONY: test lint migrate up down

test:
	uv run --project backend pytest

lint:
	uv run --project backend ruff check backend

migrate:
	uv run --project backend alembic -c backend/alembic.ini upgrade head

up:
	docker compose up --build

down:
	docker compose down
