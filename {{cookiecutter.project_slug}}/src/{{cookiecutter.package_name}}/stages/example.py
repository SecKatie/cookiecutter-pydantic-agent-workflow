from __future__ import annotations

from pydantic_ai.usage import UsageLimits

from ..agents.discovery_agent import DiscoveryDeps, discovery_agent
from ..agents.planning_agent import PlanningDeps, planning_agent
from ..models.example_workflow import ExampleWorkflowResult
from ..models.inputs import PipelineInput
from ..pipeline import run_agent


async def run_example(pipeline_input: PipelineInput) -> ExampleWorkflowResult:
    """Run the example multi-agent workflow."""
    discovery_deps = await run_agent(
        discovery_agent,
        lambda: DiscoveryDeps(
            pipeline_input=pipeline_input,
            workspace_dir=pipeline_input.workspace_dir,
        ),
        "Create a concrete discovery handoff for a downstream planning agent.",
        usage_limits=UsageLimits(request_limit=75),
        label="Discovery",
    )
    if not discovery_deps.notes:
        raise RuntimeError("Discovery completed without producing any discovery notes.")

    planning_deps = await run_agent(
        planning_agent,
        lambda: PlanningDeps(
            pipeline_input=pipeline_input,
            discovery_notes=dict(discovery_deps.notes),
        ),
        "Turn the discovery notes into a concrete execution plan.",
        usage_limits=UsageLimits(request_limit=75),
        label="Planning",
    )
    if not planning_deps.plan_items:
        raise RuntimeError("Planning completed without producing any plan items.")

    return ExampleWorkflowResult(
        discovery_notes=discovery_deps.notes,
        plan_items=planning_deps.plan_items,
    )
