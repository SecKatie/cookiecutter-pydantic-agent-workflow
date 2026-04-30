from __future__ import annotations

from dataclasses import dataclass

from pydantic_ai import Agent, RunContext

from ..capabilities import default_capabilities
from ..config import get_model
from ..models.example_workflow import DiscoveryNote, PlanningOutput
from ..models.inputs import PipelineInput


@dataclass
class PlanningDeps:
    # Read-only inputs
    pipeline_input: PipelineInput
    discovery_notes: dict[str, DiscoveryNote]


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


@planning_agent.tool
async def list_discovery_notes(ctx: RunContext[PlanningDeps]) -> str:
    """List the discovery note ids available for planning."""
    notes = ctx.deps.discovery_notes
    if not notes:
        return "No discovery notes available."
    lines = [f"Total discovery notes: {len(notes)}"]
    for note in sorted(notes.values(), key=lambda item: item.id):
        lines.append(f"  [{note.importance}] {note.id}: {note.area}")
    return "\n".join(lines)


__all__ = ["PlanningDeps", "planning_agent"]
