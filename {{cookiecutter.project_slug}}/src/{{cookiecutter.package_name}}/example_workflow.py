"""Editable example workflow for the generated pipeline."""

from __future__ import annotations

from pydantic_ai.usage import UsageLimits

from .dbos_runtime import run_agent
from .example_discover_agent import (
    DiscoveryDeps,
    DiscoveryOutput,
    discovery_agent,
)
from .example_models import ExampleWorkflowResult
from .example_planner_agent import (
    PlanningDeps,
    PlanningOutput,
    planning_agent,
)
from .models.inputs import PipelineInput


def build_pipeline_input(
    product: str,
    version: str,
    *,
    workspace_dir: str = ".",
) -> PipelineInput:
    return PipelineInput(
        product=product,
        version=version,
        workspace_dir=workspace_dir,
    )


async def discover(
    pipeline_input: PipelineInput,
    run_id: str,
) -> DiscoveryOutput:
    return await run_agent(
        discovery_agent,
        DiscoveryDeps(
            pipeline_input=pipeline_input,
            workspace_dir=pipeline_input.workspace_dir,
        ),
        "Create a concrete discovery handoff for a downstream planning agent.",
        usage_limits=UsageLimits(request_limit=75),
        run_id=run_id,
    )


async def plan(
    pipeline_input: PipelineInput,
    discovery_output: DiscoveryOutput,
    run_id: str,
) -> PlanningOutput:
    discovery_notes = {note.id: note for note in discovery_output.notes}

    return await run_agent(
        planning_agent,
        PlanningDeps(
            pipeline_input=pipeline_input,
            discovery_notes=discovery_notes,
        ),
        "Turn the discovery notes into a concrete execution plan.",
        usage_limits=UsageLimits(request_limit=75),
        run_id=run_id,
    )


def build_result(
    discovery_output: DiscoveryOutput,
    planning_output: PlanningOutput,
) -> ExampleWorkflowResult:
    discovery_notes = {note.id: note for note in discovery_output.notes}
    plan_items = {item.id: item for item in planning_output.plan_items}

    return ExampleWorkflowResult(
        discovery_notes=discovery_notes,
        plan_items=plan_items,
    )


async def run_custom_workflow(
    pipeline_input: PipelineInput,
    run_id: str,
) -> ExampleWorkflowResult:
    discovery_output = await discover(pipeline_input, run_id)
    planning_output = await plan(pipeline_input, discovery_output, run_id)
    return build_result(discovery_output, planning_output)


__all__ = [
    "build_pipeline_input",
    "build_result",
    "discover",
    "plan",
    "run_custom_workflow",
]
