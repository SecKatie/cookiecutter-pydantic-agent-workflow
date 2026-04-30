from __future__ import annotations

import pytest
from click.testing import CliRunner

from {{ cookiecutter.package_name }} import cli as cli_module
from {{ cookiecutter.package_name }}.example_models import ExampleWorkflowResult
from {{ cookiecutter.package_name }}.example_planner_agent import PlanItem


def _result() -> ExampleWorkflowResult:
    return ExampleWorkflowResult(
        plan_items={
            "plan-auth": PlanItem(
                id="plan-auth",
                title="Ship auth migration plan",
                description="Define rollout steps and owners.",
                priority="p1",
                owner="Platform",
                source_note_ids=["scope-auth"],
            )
        }
    )


def test_run_uses_durable_workflow_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_run_example_pipeline_sync(
        product: str,
        version: str,
        *,
        workspace_dir: str = ".",
    ) -> tuple[str, ExampleWorkflowResult]:
        assert product == "Example"
        assert version == "1.0"
        assert workspace_dir == "."
        return "{{ cookiecutter.cli_name }}:Example:1.0:abc123", _result()

    monkeypatch.setattr(
        cli_module,
        "run_example_pipeline_sync",
        fake_run_example_pipeline_sync,
    )

    result = CliRunner().invoke(
        cli_module.cli,
        ["run", "--product", "Example", "--version", "1.0"],
    )

    assert result.exit_code == 0
    assert "{{ cookiecutter.cli_name }}:Example:1.0:" in result.output


def test_example_uses_durable_workflow(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_run_example_pipeline_sync(
        product: str,
        version: str,
        *,
        workspace_dir: str = ".",
    ) -> tuple[str, ExampleWorkflowResult]:
        assert product == "Example"
        assert version == "1.0"
        assert workspace_dir == "."
        return "{{ cookiecutter.cli_name }}:Example:1.0:abc123", _result()

    monkeypatch.setattr(
        cli_module,
        "run_example_pipeline_sync",
        fake_run_example_pipeline_sync,
    )

    result = CliRunner().invoke(
        cli_module.cli,
        ["example", "--product", "Example", "--version", "1.0"],
    )

    assert result.exit_code == 0
    assert "{{ cookiecutter.cli_name }}:Example:1.0:" in result.output


def test_run_rejects_no_durable_flag() -> None:
    result = CliRunner().invoke(
        cli_module.cli,
        ["run", "--product", "Example", "--version", "1.0", "--no-durable"],
    )

    assert result.exit_code != 0
    assert "No such option: --no-durable" in result.output
