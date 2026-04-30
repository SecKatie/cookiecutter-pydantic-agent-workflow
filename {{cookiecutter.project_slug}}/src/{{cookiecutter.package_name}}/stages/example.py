from __future__ import annotations

from pydantic_ai.usage import UsageLimits

from ..agents.discovery_agent import DiscoveryDeps, discovery_agent
from ..agents.planning_agent import PlanningDeps, planning_agent
from ..models.example_workflow import ExampleWorkflowResult
from ..models.inputs import PipelineInput
from ..pipeline import run_agent
from ..workflow_ids import agent_workflow_id


async def run_example(
    pipeline_input: PipelineInput,
    *,
    durable_run_id: str | None = None,
) -> ExampleWorkflowResult:
    """Run the example multi-agent workflow."""
    discovery_output = await run_agent(
        discovery_agent,
        lambda: DiscoveryDeps(
            pipeline_input=pipeline_input,
            workspace_dir=pipeline_input.workspace_dir,
        ),
        "Create a concrete discovery handoff for a downstream planning agent.",
        usage_limits=UsageLimits(request_limit=75),
        label="Discovery",
        durable_workflow_id=(
            agent_workflow_id(durable_run_id, "example-discovery")
            if durable_run_id
            else None
        ),
    )
    discovery_notes = {note.id: note for note in discovery_output.notes}
    if not discovery_notes:
        raise RuntimeError("Discovery completed without producing any discovery notes.")
    if len(discovery_notes) != len(discovery_output.notes):
        raise RuntimeError("Discovery produced duplicate discovery note ids.")

    planning_output = await run_agent(
        planning_agent,
        lambda: PlanningDeps(
            pipeline_input=pipeline_input,
            discovery_notes=discovery_notes,
        ),
        "Turn the discovery notes into a concrete execution plan.",
        usage_limits=UsageLimits(request_limit=75),
        label="Planning",
        durable_workflow_id=(
            agent_workflow_id(durable_run_id, "example-planning")
            if durable_run_id
            else None
        ),
    )
    plan_items = {item.id: item for item in planning_output.plan_items}
    if not plan_items:
        raise RuntimeError("Planning completed without producing any plan items.")
    if len(plan_items) != len(planning_output.plan_items):
        raise RuntimeError("Planning produced duplicate plan item ids.")

    unknown_note_ids = sorted(
        {
            note_id
            for item in planning_output.plan_items
            for note_id in item.source_note_ids
            if note_id not in discovery_notes
        }
    )
    if unknown_note_ids:
        raise RuntimeError(
            "Planning referenced unknown discovery note ids: "
            + ", ".join(unknown_note_ids)
        )

    return ExampleWorkflowResult(
        discovery_notes=discovery_notes,
        plan_items=plan_items,
    )
