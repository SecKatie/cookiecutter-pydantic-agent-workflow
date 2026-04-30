"""Planning-stage toolset for inspecting in-memory handoffs."""

from __future__ import annotations

from pydantic_ai import FunctionToolset, RunContext

from ..models.agent_deps import PlanningDeps

planning_toolset: FunctionToolset[PlanningDeps] = FunctionToolset(
    instructions="Use `list_discovery_notes` to inspect the current in-memory discovery handoff.",
    metadata={"side_effect_profile": "pure-record"},
)


@planning_toolset.tool
async def list_discovery_notes(ctx: RunContext[PlanningDeps]) -> str:
    """List the discovery note ids available for planning."""
    notes = ctx.deps.discovery_notes
    if not notes:
        return "No discovery notes available."
    lines = [f"Total discovery notes: {len(notes)}"]
    for note in sorted(notes.values(), key=lambda item: item.id):
        lines.append(f"  [{note.importance}] {note.id}: {note.area}")
    return "\n".join(lines)
