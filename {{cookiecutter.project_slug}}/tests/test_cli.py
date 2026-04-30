from __future__ import annotations

import os
import sys
from types import SimpleNamespace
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


def test_serve_a2a_runs_orchestrator_app(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, object]] = []

    def fake_run(app: str, **kwargs: object) -> None:
        calls.append({"app": app, **kwargs})

    monkeypatch.setitem(sys.modules, "uvicorn", SimpleNamespace(run=fake_run))
    monkeypatch.delenv("{{ cookiecutter.package_name | upper }}_A2A_URL", raising=False)

    result = CliRunner().invoke(
        cli_module.cli,
        ["serve-a2a", "--host", "0.0.0.0", "--port", "9000"],
    )

    assert result.exit_code == 0
    assert calls == [
        {
            "app": "{{ cookiecutter.package_name }}.a2a:app",
            "host": "0.0.0.0",
            "port": 9000,
            "reload": False,
        }
    ]
    assert (
        "{{ cookiecutter.package_name | upper }}_A2A_URL" in os.environ
    )
    assert os.environ["{{ cookiecutter.package_name | upper }}_A2A_URL"] == (
        "http://127.0.0.1:9000"
    )


def test_serve_a2a_uses_public_url(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, object]] = []

    def fake_run(app: str, **kwargs: object) -> None:
        calls.append({"app": app, **kwargs})

    monkeypatch.setitem(sys.modules, "uvicorn", SimpleNamespace(run=fake_run))
    monkeypatch.delenv("{{ cookiecutter.package_name | upper }}_A2A_URL", raising=False)

    result = CliRunner().invoke(
        cli_module.cli,
        [
            "serve-a2a",
            "--host",
            "127.0.0.1",
            "--port",
            "9000",
            "--public-url",
            "http://localhost:9000",
        ],
    )

    assert result.exit_code == 0
    assert calls[0]["app"] == "{{ cookiecutter.package_name }}.a2a:app"
    assert os.environ["{{ cookiecutter.package_name | upper }}_A2A_URL"] == (
        "http://localhost:9000"
    )


def test_evals_command_prints_report(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeReport:
        def print(self, **kwargs: Any) -> None:
            assert kwargs["console"] is cli_module.console
            assert kwargs["include_metadata"] is True
            cli_module.console.print("Evaluation Summary: example_workflow")

    async def fake_run_example_eval(*, progress: bool) -> FakeReport:
        assert progress is False
        return FakeReport()

    monkeypatch.setattr(cli_module, "run_example_eval", fake_run_example_eval)

    result = CliRunner().invoke(cli_module.cli, ["evals"])

    assert result.exit_code == 0
    assert "Evaluation Summary: example_workflow" in result.output
