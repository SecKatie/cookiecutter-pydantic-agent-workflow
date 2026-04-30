from __future__ import annotations

from typing import Any

import pytest
from click.testing import CliRunner

from {{ cookiecutter.package_name }} import cli as cli_module
from {{ cookiecutter.package_name }}.example_planner_agent import PlanItem
from {{ cookiecutter.package_name }}.example_workflow import ExampleWorkflowResult


def _result() -> ExampleWorkflowResult:
    return ExampleWorkflowResult(
        plan_items={
            "plan-auth": PlanItem(
                id="plan-auth",
                plan="Ship auth migration plan.",
            )
        }
    )


def test_run_uses_durable_workflow_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_example_workflow(pipeline_input: Any) -> ExampleWorkflowResult:
        assert pipeline_input.product == "Example"
        assert pipeline_input.version == "1.0"
        assert pipeline_input.workspace_dir == "."
        return _result()

    monkeypatch.setattr(cli_module, "example_workflow", fake_example_workflow)

    result = CliRunner().invoke(
        cli_module.cli,
        ["run", "--product", "Example", "--version", "1.0"],
    )

    assert result.exit_code == 0
    assert "Pipeline complete." in result.output


def test_example_uses_durable_workflow(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_example_workflow(pipeline_input: Any) -> ExampleWorkflowResult:
        assert pipeline_input.product == "Example"
        assert pipeline_input.version == "1.0"
        assert pipeline_input.workspace_dir == "."
        return _result()

    monkeypatch.setattr(cli_module, "example_workflow", fake_example_workflow)

    result = CliRunner().invoke(
        cli_module.cli,
        ["example", "--product", "Example", "--version", "1.0"],
    )

    assert result.exit_code == 0
    assert "Example workflow complete." in result.output


def test_run_rejects_no_durable_flag() -> None:
    result = CliRunner().invoke(
        cli_module.cli,
        ["run", "--product", "Example", "--version", "1.0", "--no-durable"],
    )

    assert result.exit_code != 0
    assert "No such option: --no-durable" in result.output
