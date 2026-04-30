"""Agent2Agent server for remotely starting example workflow phases."""

from __future__ import annotations

import os
from typing import Any

from dbos import DBOS
from pydantic_ai import Agent

from .config import get_model
from .example_discover_agent import DiscoveryResult
from .example_planner_agent import PlanningResult
from .example_workflow import (
    ExampleWorkflowResult,
    discover,
    example_workflow,
    plan,
)
from .models.inputs import PipelineInput

_A2A_URL_ENV_VAR = "{{ cookiecutter.package_name | upper }}_A2A_URL"

ORCHESTRATOR_SYSTEM_PROMPT = """\
You are the workflow orchestrator for {{ cookiecutter.project_name }}.

# Mission
Help remote agents start the full durable workflow or run discovery and planning
as separate phases.

# Workflow
1. Collect the product name, version, and optional workspace directory.
2. Use `run_example_workflow` when the caller wants the complete pipeline.
3. Use `run_discovery` when the caller wants only the discovery handoff.
4. Use `run_planning` when the caller provides a discovery result and wants only
   the planning phase.
5. Return the typed result from whichever phase you called.
"""


workflow_orchestrator_agent = Agent(
    get_model(),
    name="workflow-orchestrator",
    instructions=ORCHESTRATOR_SYSTEM_PROMPT,
)


@workflow_orchestrator_agent.tool_plain
async def run_example_workflow(
    product: str,
    version: str,
    workspace_dir: str = ".",
) -> ExampleWorkflowResult:
    """Run the full DBOS-backed example workflow and return its typed result."""
    workflow_input = PipelineInput(
        product=product,
        version=version,
        workspace_dir=workspace_dir,
    )
    return await example_workflow(workflow_input)


@workflow_orchestrator_agent.tool_plain
async def run_discovery(
    product: str,
    version: str,
    workspace_dir: str = ".",
) -> DiscoveryResult:
    """Run the DBOS-backed discovery phase and return its typed handoff."""
    workflow_input = PipelineInput(
        product=product,
        version=version,
        workspace_dir=workspace_dir,
    )
    return await discover(workflow_input)


@workflow_orchestrator_agent.tool_plain
async def run_planning(
    product: str,
    version: str,
    discovery_result: DiscoveryResult,
    workspace_dir: str = ".",
) -> PlanningResult:
    """Run the DBOS-backed planning phase from a discovery handoff."""
    workflow_input = PipelineInput(
        product=product,
        version=version,
        workspace_dir=workspace_dir,
    )
    return await plan(workflow_input, discovery_result)


def create_app(url: str | None = None) -> Any:
    """Create the A2A ASGI application for the workflow orchestrator."""
    DBOS.launch()
    return workflow_orchestrator_agent.to_a2a(
        name="{{ cookiecutter.project_name }} Workflow Orchestrator",
        url=url or os.environ.get(_A2A_URL_ENV_VAR, "http://localhost:8000"),
        description=(
            "Remote A2A agent that can start the full durable workflow or run "
            "discovery and planning separately."
        ),
    )


app = create_app()


__all__ = [
    "ORCHESTRATOR_SYSTEM_PROMPT",
    "_A2A_URL_ENV_VAR",
    "app",
    "create_app",
    "run_discovery",
    "run_example_workflow",
    "run_planning",
    "workflow_orchestrator_agent",
]
