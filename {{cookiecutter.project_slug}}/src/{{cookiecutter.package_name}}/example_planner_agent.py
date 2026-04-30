from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, Field, model_validator
from pydantic_ai import Agent, ModelRetry, RunContext

from .capabilities import default_capabilities
from .config import get_model
from .example_discover_agent import DiscoveryNote
from .models.inputs import PipelineInput
from .toolsets.planning import planning_toolset

PLANNING_SYSTEM_PROMPT = """\
You are the planning agent for {{ cookiecutter.project_name }}.

# Mission
Turn the discovery notes into a concrete execution plan that another team could
pick up immediately.

# Workflow
1. Review the discovery notes provided in context.
2. Return 3-5 concrete plan items as the final structured output.
3. Cite at least one discovery note in `source_note_ids` for every plan item.
4. Use `depends_on` only for real sequencing constraints.
5. Use `list_discovery_notes` if you need to re-read the source material.

# Plan Item Fields
- id: short stable identifier such as "plan-auth"
- title: concise action title
- description: what needs to happen
- priority: p0 | p1 | p2
- owner: likely owner for the action
- source_note_ids: one or more discovery note ids that justify the work
- depends_on: optional plan item ids that must land first
"""


class PlanItem(BaseModel):
    id: str
    title: str
    description: str
    priority: Literal["p0", "p1", "p2"]
    owner: str
    source_note_ids: list[str] = Field(default_factory=list, min_length=1)
    depends_on: list[str] = Field(default_factory=list)


class PlanningOutput(BaseModel):
    plan_items: list[PlanItem] = Field(default_factory=list, min_length=1)

    @model_validator(mode="after")
    def require_consistent_plan_ids(self) -> PlanningOutput:
        item_ids = [item.id for item in self.plan_items]
        if len(item_ids) != len(set(item_ids)):
            raise ValueError("Plan item ids must be unique.")

        known_ids = set(item_ids)
        unknown_dependencies = sorted(
            {
                dependency_id
                for item in self.plan_items
                for dependency_id in item.depends_on
                if dependency_id not in known_ids
            }
        )
        if unknown_dependencies:
            raise ValueError(
                "Plan item dependencies must reference known plan item ids: "
                + ", ".join(unknown_dependencies)
            )
        return self


@dataclass(kw_only=True)
class PlanningDeps:
    """Dependencies available to the planning agent and its toolsets."""

    pipeline_input: PipelineInput
    discovery_notes: dict[str, DiscoveryNote] = field(default_factory=dict)


planning_agent: Agent[PlanningDeps, PlanningOutput] = Agent(
    get_model(),
    name="example-planning",
    deps_type=PlanningDeps,
    output_type=PlanningOutput,
    instructions=PLANNING_SYSTEM_PROMPT,
    toolsets=[planning_toolset],
    capabilities=[default_capabilities],
)


def _render_discovery_notes(notes: dict[str, DiscoveryNote]) -> str:
    if not notes:
        return "No discovery notes were provided."

    lines = ["# Discovery Notes"]
    for note in sorted(notes.values(), key=lambda item: item.id):
        lines.extend(
            [
                f"## {note.id} - {note.area}",
                f"- Importance: {note.importance}",
                f"- Suggested owner: {note.suggested_owner}",
                f"- Summary: {note.summary}",
            ]
        )
        if note.open_question:
            lines.append(f"- Open question: {note.open_question}")
    return "\n".join(lines)


@planning_agent.instructions
def inject_planning_context(ctx: RunContext[PlanningDeps]) -> str:
    """Inject the discovery handoff into the planning prompt."""
    inp = ctx.deps.pipeline_input
    return (
        f"# Product: {inp.product} (version {inp.version})\n"
        f"{_render_discovery_notes(ctx.deps.discovery_notes)}"
    )


@planning_agent.output_validator
def validate_planning_output(
    ctx: RunContext[PlanningDeps],
    output: PlanningOutput,
) -> PlanningOutput:
    """Retry planning if it cites discovery notes outside the handoff."""
    known_note_ids = set(ctx.deps.discovery_notes)
    unknown_note_ids = sorted(
        {
            note_id
            for item in output.plan_items
            for note_id in item.source_note_ids
            if note_id not in known_note_ids
        }
    )
    if unknown_note_ids:
        raise ModelRetry(
            "Plan items cited unknown discovery note ids: "
            + ", ".join(unknown_note_ids)
        )
    return output


__all__ = [
    "PLANNING_SYSTEM_PROMPT",
    "PlanItem",
    "PlanningDeps",
    "PlanningOutput",
    "planning_agent",
]
