.PHONY: install infra-up infra-down validate parse ingest api frontend test lint evaluate

install:
	uv sync --all-groups

infra-up:
	docker compose up -d qdrant redis

infra-down:
	docker compose down

validate:
	uv run python -m bank_research_ai.cli validate-documents

parse:
	uv run python -m bank_research_ai.cli parse-documents

ingest:
	uv run python -m bank_research_ai.cli ingest

api:
	uv run uvicorn bank_research_ai.api.main:app --reload

frontend:
	uv run streamlit run frontend/app.py

test:
	uv run pytest --cov=bank_research_ai --cov-report=term-missing

lint:
	uv run ruff format --check src tests frontend
	uv run ruff check src tests frontend

evaluate:
	uv run python -m bank_research_ai.cli evaluate
