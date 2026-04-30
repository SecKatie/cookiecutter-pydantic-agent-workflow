from __future__ import annotations

import importlib
from typing import Any

import pytest

from {{ cookiecutter.package_name }}.example_discover_agent import (
    DiscoveryNote,
    DiscoveryResult,
)
from {{ cookiecutter.package_name }}.example_planner_agent import PlanItem
from {{ cookiecutter.package_name }}.example_workflow import (
    ExampleWorkflowResult,
)


def _import_a2a_module(monkeypatch: pytest.MonkeyPatch):
    from dbos import DBOS
    from pydantic_ai import Agent

    monkeypatch.setattr(DBOS, "launch", lambda: None)
    monkeypatch.setattr(
        Agent,
        "to_a2a",
        lambda self, **kwargs: {"agent_name": self.name, **kwargs},
    )
    return importlib.import_module("{{ cookiecutter.package_name }}.a2a")


async def test_run_example_workflow_calls_durable_workflow(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    a2a_module = _import_a2a_module(monkeypatch)

    async def fake_example_workflow(pipeline_input: Any) -> ExampleWorkflowResult:
        assert pipeline_input.product == "Example"
        assert pipeline_input.version == "1.0"
        assert pipeline_input.workspace_dir == "/tmp/workspace"
        return ExampleWorkflowResult(
            plan_items={
                "plan-auth": PlanItem(
                    id="plan-auth",
                    plan="Ship auth migration plan.",
                )
            }
        )

    monkeypatch.setattr(a2a_module, "example_workflow", fake_example_workflow)

    result = await a2a_module.run_example_workflow(
        product="Example",
        version="1.0",
        workspace_dir="/tmp/workspace",
    )

    assert result.plan_items["plan-auth"].plan == "Ship auth migration plan."


async def test_run_discovery_calls_discovery_phase(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    a2a_module = _import_a2a_module(monkeypatch)
    discovery_result = DiscoveryResult(
        notes=[
            DiscoveryNote(
                id="scope-auth",
                note="Authentication flows need rollout sequencing.",
            )
        ]
    )

    async def fake_discover(pipeline_input: Any) -> DiscoveryResult:
        assert pipeline_input.product == "Example"
        assert pipeline_input.version == "1.0"
        assert pipeline_input.workspace_dir == "/tmp/workspace"
        return discovery_result

    monkeypatch.setattr(a2a_module, "discover", fake_discover)

    result = await a2a_module.run_discovery(
        product="Example",
        version="1.0",
        workspace_dir="/tmp/workspace",
    )

    assert result == discovery_result


async def test_run_planning_calls_planning_phase(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    a2a_module = _import_a2a_module(monkeypatch)
    discovery_result = DiscoveryResult(
        notes=[
            DiscoveryNote(
                id="scope-auth",
                note="Authentication flows need rollout sequencing.",
            )
        ]
    )

    async def fake_plan(
        pipeline_input: Any,
        passed_discovery_result: DiscoveryResult,
    ) -> Any:
        assert pipeline_input.product == "Example"
        assert pipeline_input.version == "1.0"
        assert pipeline_input.workspace_dir == "/tmp/workspace"
        assert passed_discovery_result == discovery_result
        from {{ cookiecutter.package_name }}.example_planner_agent import PlanningResult

        return PlanningResult(
            plan_items=[
                PlanItem(
                    id="plan-auth",
                    plan="Ship auth migration plan.",
                )
            ]
        )

    monkeypatch.setattr(a2a_module, "plan", fake_plan)

    result = await a2a_module.run_planning(
        product="Example",
        version="1.0",
        discovery_result=discovery_result,
        workspace_dir="/tmp/workspace",
    )

    assert result.plan_items[0].plan == "Ship auth migration plan."


def test_create_app_exposes_workflow_orchestrator(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    a2a_module = _import_a2a_module(monkeypatch)

    app = a2a_module.create_app()

    assert app["agent_name"] == "workflow-orchestrator"
    assert app["name"] == "{{ cookiecutter.project_name }} Workflow Orchestrator"


def test_create_app_advertises_configured_url(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    a2a_module = _import_a2a_module(monkeypatch)

    app = a2a_module.create_app(url="http://127.0.0.1:8001")

    assert app["url"] == "http://127.0.0.1:8001"
