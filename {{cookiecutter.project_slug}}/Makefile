.PHONY: lint format typecheck test test-integration evals check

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

evals:
	uv run {{ cookiecutter.cli_name }} evals

check: lint typecheck test
