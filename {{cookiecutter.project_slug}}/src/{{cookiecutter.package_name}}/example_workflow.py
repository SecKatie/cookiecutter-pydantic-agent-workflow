"""Editable example workflow for the generated pipeline."""

from __future__ import annotations

import logfire
from dbos import DBOS
from pydantic import BaseModel, Field

from .config import get_settings
from .example_discover_agent import (
    DiscoveryDeps,
    DiscoveryNote,
    DiscoveryResult,
    durable_discovery_agent,
)
from .example_planner_agent import (
    PlanItem,
    PlanningDeps,
    PlanningResult,
    durable_planning_agent,
)
from .models.inputs import PipelineInput


class ExampleWorkflowResult(BaseModel):
    discovery_notes: dict[str, DiscoveryNote] = Field(default_factory=dict)
    plan_items: dict[str, PlanItem] = Field(default_factory=dict)

    def summary(self) -> str:
        return (
            f"{len(self.discovery_notes)} discovery notes, "
            f"{len(self.plan_items)} plan items."
        )

    def plan_item_summaries(self) -> list[str]:
        return [
            f"{item.id}: {item.plan}"
            for item in sorted(
                self.plan_items.values(),
                key=lambda plan_item: plan_item.id,
            )
        ]


async def discover(pipeline_input: PipelineInput) -> DiscoveryResult:
    with logfire.span(
        "example.discover",
        product=pipeline_input.product,
        version=pipeline_input.version,
    ):
        deps = DiscoveryDeps(
            pipeline_input=pipeline_input,
            workspace_dir=pipeline_input.workspace_dir,
        )
        await durable_discovery_agent.run(
            "Create a concrete discovery handoff for a downstream planning agent.",
            deps=deps,
        )
        return deps.result


async def plan(
    pipeline_input: PipelineInput,
    discovery_result: DiscoveryResult,
) -> PlanningResult:
    with logfire.span(
        "example.plan",
        product=pipeline_input.product,
        version=pipeline_input.version,
        discovery_note_count=len(discovery_result.notes),
    ):
        deps = PlanningDeps(
            pipeline_input=pipeline_input,
            discovery_result=discovery_result,
        )
        await durable_planning_agent.run(
            "Turn the discovery notes into a concrete execution plan.",
            deps=deps,
        )
        return deps.result


@DBOS.step()
async def persist_result(result: ExampleWorkflowResult) -> str:
    """Write the workflow result to disk under `app_dir/results/`.

    Marked `@DBOS.step()` so the disk write runs once per durable run; on retry,
    DBOS replays the recorded return value instead of writing the file again.
    Use steps for any non-deterministic side effect (I/O, network, time, randomness).
    """
    with logfire.span(
        "example.persist_result",
        discovery_note_count=len(result.discovery_notes),
        plan_item_count=len(result.plan_items),
    ):
        output_dir = get_settings().app_dir.expanduser() / "results"
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / f"{DBOS.workflow_id}.json"
        output_path.write_text(result.model_dump_json(indent=2))
        return str(output_path)


@DBOS.workflow()
async def example_workflow(workflow_input: PipelineInput) -> ExampleWorkflowResult:
    with logfire.span(
        "example.workflow",
        product=workflow_input.product,
        version=workflow_input.version,
    ):
        discovery_result = await discover(workflow_input)
        planning_result = await plan(workflow_input, discovery_result)
        result = ExampleWorkflowResult(
            discovery_notes={note.id: note for note in discovery_result.notes},
            plan_items={item.id: item for item in planning_result.plan_items},
        )
        await persist_result(result)
        return result


__all__ = ["ExampleWorkflowResult", "example_workflow", "persist_result"]
