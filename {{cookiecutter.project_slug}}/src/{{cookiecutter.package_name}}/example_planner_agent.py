from __future__ import annotations

from dataclasses import dataclass, field

from pydantic import BaseModel, Field, model_validator
from pydantic_ai import Agent, ModelRetry, RunContext

from .capabilities import default_capabilities
from .config import get_model
from .dbos_runtime import DurableAgent
from .example_discover_agent import DiscoveryNote, DiscoveryResult
from .models.inputs import PipelineInput

PLANNING_SYSTEM_PROMPT = """\
You are the planning agent for {{ cookiecutter.project_name }}.

# Mission
Turn the discovery notes into a concrete execution plan that another team could
pick up immediately.

# Workflow
1. Review the discovery notes provided in context.
2. Use the plan item tools to create and manage the final execution plan.
3. Use `list_discovery_notes` if you need to re-read the source material.
4. When the plan item list is complete, summarize what you changed.
"""


class PlanItem(BaseModel):
    id: str = Field(description='Short stable identifier, such as "plan-auth".')
    plan: str = Field(description="Concrete action for the downstream team.")


class PlanningResult(BaseModel):
    plan_items: list[PlanItem] = Field(
        default_factory=list,
        min_length=1,
        description="Concrete execution plan items.",
    )

    @model_validator(mode="after")
    def require_consistent_plan_ids(self) -> PlanningResult:
        item_ids = [item.id for item in self.plan_items]
        if len(item_ids) != len(set(item_ids)):
            raise ValueError("Plan item ids must be unique.")

        return self


@dataclass(kw_only=True)
class PlanningDeps:
    """Dependencies available to the planning agent and its toolsets."""

    pipeline_input: PipelineInput
    discovery_result: DiscoveryResult
    result: PlanningResult = field(default_factory=PlanningResult)

    def render_discovery_notes(self) -> str:
        if not self.discovery_result.notes:
            return "No discovery notes were provided."

        lines = ["# Discovery Notes"]
        for note in sorted(self.discovery_result.notes, key=lambda item: item.id):
            lines.extend(
                [
                    f"## {note.id}",
                    note.note,
                ]
            )
        return "\n".join(lines)

    def prompt_context(self) -> str:
        return (
            f"# Product: {self.pipeline_input.product} "
            f"(version {self.pipeline_input.version})\n"
            f"{self.render_discovery_notes()}"
        )

    def list_discovery_notes(self) -> list[DiscoveryNote]:
        return sorted(self.discovery_result.notes, key=lambda note: note.id)

    def list_plan_items(self) -> list[PlanItem]:
        return sorted(self.result.plan_items, key=lambda item: item.id)

    def add_plan_item(self, item_id: str, plan: str) -> PlanItem:
        if any(existing.id == item_id for existing in self.result.plan_items):
            raise ModelRetry(f"Plan item {item_id!r} already exists.")
        item = PlanItem(id=item_id, plan=plan)
        self.result.plan_items.append(item)
        return item

    def replace_plan_item(self, item_id: str, plan: str) -> PlanItem:
        for index, existing in enumerate(self.result.plan_items):
            if existing.id == item_id:
                item = PlanItem(id=item_id, plan=plan)
                self.result.plan_items[index] = item
                return item
        raise ModelRetry(f"Plan item {item_id!r} does not exist.")

    def delete_plan_item(self, item_id: str) -> str:
        for index, item in enumerate(self.result.plan_items):
            if item.id == item_id:
                del self.result.plan_items[index]
                return f"Deleted plan item {item_id}."
        raise ModelRetry(f"Plan item {item_id!r} does not exist.")


planning_agent = Agent(
    get_model(),
    name="example-planning",
    deps_type=PlanningDeps,
    instructions=PLANNING_SYSTEM_PROMPT,
    capabilities=[default_capabilities],
)


@planning_agent.instructions
def inject_planning_context(ctx: RunContext[PlanningDeps]) -> str:
    """Inject the discovery handoff into the planning prompt."""
    return ctx.deps.prompt_context()


@planning_agent.tool
def list_discovery_notes(ctx: RunContext[PlanningDeps]) -> list[DiscoveryNote]:
    """List the discovery notes available for planning."""
    return ctx.deps.list_discovery_notes()


@planning_agent.tool
def add_plan_item(
    ctx: RunContext[PlanningDeps],
    item_id: str,
    plan: str,
) -> PlanItem:
    """Add a new plan item to the in-memory execution plan."""
    return ctx.deps.add_plan_item(item_id, plan)


@planning_agent.tool
def list_plan_items(ctx: RunContext[PlanningDeps]) -> list[PlanItem]:
    """List the current plan items."""
    return ctx.deps.list_plan_items()


@planning_agent.tool
def replace_plan_item(
    ctx: RunContext[PlanningDeps],
    item_id: str,
    plan: str,
) -> PlanItem:
    """Replace the text for an existing plan item id."""
    return ctx.deps.replace_plan_item(item_id, plan)


@planning_agent.tool
def delete_plan_item(ctx: RunContext[PlanningDeps], item_id: str) -> str:
    """Delete a plan item by id."""
    return ctx.deps.delete_plan_item(item_id)


durable_planning_agent = DurableAgent(planning_agent)


__all__ = [
    "PLANNING_SYSTEM_PROMPT",
    "PlanItem",
    "PlanningDeps",
    "PlanningResult",
    "durable_planning_agent",
    "planning_agent",
]
