from __future__ import annotations

import pytest
from click.testing import CliRunner

from {{ cookiecutter.package_name }} import cli as cli_module
from {{ cookiecutter.package_name }}.durable_workflows import (
    DurableRunRequest,
    DurableRunResult,
)
from {{ cookiecutter.package_name }}.models.example_workflow import ExampleWorkflowResult, PlanItem


def _result() -> ExampleWorkflowResult:
    return ExampleWorkflowResult(
        plan_items={
            "plan-auth": PlanItem(
                id="plan-auth",
                title="Ship auth migration plan",
                description="Define rollout steps and owners.",
                priority="p1",
                owner="Platform",
            )
        }
    )


def test_run_uses_durable_workflow_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_enqueue(request: DurableRunRequest) -> DurableRunResult:
        assert request.pipeline_input.product == "Example"
        return DurableRunResult(run_id="run-123", result=_result())

    monkeypatch.setattr(cli_module, "enqueue_example_workflow", fake_enqueue)

    result = CliRunner().invoke(
        cli_module.cli,
        ["run", "--product", "Example", "--version", "1.0"],
    )

    assert result.exit_code == 0
    assert "run-123" in result.output


def test_example_uses_durable_workflow(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_enqueue(request: DurableRunRequest) -> DurableRunResult:
        assert request.pipeline_input.product == "Example"
        return DurableRunResult(run_id="run-123", result=_result())

    monkeypatch.setattr(cli_module, "enqueue_example_workflow", fake_enqueue)

    result = CliRunner().invoke(
        cli_module.cli,
        ["example", "--product", "Example", "--version", "1.0"],
    )

    assert result.exit_code == 0
    assert "run-123" in result.output


def test_run_rejects_no_durable_flag() -> None:
    result = CliRunner().invoke(
        cli_module.cli,
        ["run", "--product", "Example", "--version", "1.0", "--no-durable"],
    )

    assert result.exit_code != 0
    assert "No such option: --no-durable" in result.output
