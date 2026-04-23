.PHONY: lint format typecheck test test-integration check

lint:
	uv run ruff check .

format:
	uv run ruff format .

typecheck:
	uv run basedpyright

test:
	uv run pytest

test-integration:
	uv run pytest -m integration

check: lint typecheck test
