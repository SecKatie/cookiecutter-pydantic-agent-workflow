from __future__ import annotations

from pydantic_ai import Agent, ModelRetry, RunContext

from ..capabilities import default_capabilities
from ..config import get_model
from ..models.agent_deps import PlanningDeps
from ..models.example_workflow import DiscoveryNote, PlanningOutput
from ..toolsets.planning import planning_toolset

SYSTEM_PROMPT = """\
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

planning_agent: Agent[PlanningDeps, PlanningOutput] = Agent(
    get_model(),
    name="example-planning",
    deps_type=PlanningDeps,
    output_type=PlanningOutput,
    instructions=SYSTEM_PROMPT,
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
def inject_context(ctx: RunContext[PlanningDeps]) -> str:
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


__all__ = ["PlanningDeps", "planning_agent"]
