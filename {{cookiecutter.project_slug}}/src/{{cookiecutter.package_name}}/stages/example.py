from __future__ import annotations

from pydantic_ai.usage import UsageLimits

from ..agents.discovery_agent import DiscoveryDeps, discovery_agent
from ..agents.planning_agent import PlanningDeps, planning_agent
from ..durable_runtime import run_dbos_agent
from ..models.example_workflow import ExampleWorkflowResult
from ..models.inputs import PipelineInput
from ..workflow_ids import agent_workflow_id


async def run_example(
    pipeline_input: PipelineInput,
    *,
    durable_run_id: str,
) -> ExampleWorkflowResult:
    """Run the example multi-agent workflow."""
    discovery_output = await run_dbos_agent(
        discovery_agent,
        DiscoveryDeps(
            pipeline_input=pipeline_input,
            workspace_dir=pipeline_input.workspace_dir,
        ),
        "Create a concrete discovery handoff for a downstream planning agent.",
        usage_limits=UsageLimits(request_limit=75),
        workflow_id=agent_workflow_id(durable_run_id, "example-discovery"),
    )
    discovery_notes = {note.id: note for note in discovery_output.notes}

    planning_output = await run_dbos_agent(
        planning_agent,
        PlanningDeps(
            pipeline_input=pipeline_input,
            discovery_notes=discovery_notes,
        ),
        "Turn the discovery notes into a concrete execution plan.",
        usage_limits=UsageLimits(request_limit=75),
        workflow_id=agent_workflow_id(durable_run_id, "example-planning"),
    )
    plan_items = {item.id: item for item in planning_output.plan_items}

    return ExampleWorkflowResult(
        discovery_notes=discovery_notes,
        plan_items=plan_items,
    )
