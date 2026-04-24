from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from pydantic_ai import Agent, RunContext

from ..capabilities import default_capabilities
from ..config import get_model
from ..models.base_deps import BaseDeps
from ..models.example_workflow import DiscoveryNote
from ..models.inputs import PipelineInput
from ..toolsets.browsing import browsing_toolset
from ..toolsets.repo import repo_toolset


@dataclass
class DiscoveryDeps(BaseDeps):
    # Read-only inputs
    pipeline_input: PipelineInput

    # Mutable state - tools write here
    notes: dict[str, DiscoveryNote] = field(default_factory=dict)


SYSTEM_PROMPT = """\
You are the discovery agent for {{ cookiecutter.project_name }}.

# Mission
Break the work into concrete discovery notes that another agent can plan from.
Capture the most important workstreams, risks, or open questions for this run.

# Workflow
1. Identify 3-5 workstreams or investigation areas.
2. Use the browsing or repo tools when local source context would sharpen the handoff.
3. Use `record_note` to capture each discovery note.
4. Make every note specific enough that a downstream planning agent can act on it.
5. Use `list_notes` to review the current state before you finish.

# Discovery Note Fields
- id: short stable identifier such as "scope-auth"
- area: concise workstream or problem area
- summary: what matters and why it matters
- importance: low | medium | high
- suggested_owner: likely owner for follow-up work
- open_question: optional unresolved question that should shape planning
"""

discovery_agent: Agent[DiscoveryDeps, str] = Agent(
    get_model(),
    deps_type=DiscoveryDeps,
    output_type=str,
    instructions=SYSTEM_PROMPT,
    toolsets=[browsing_toolset, repo_toolset],
    capabilities=[default_capabilities],
)


@discovery_agent.instructions
def inject_context(ctx: RunContext[DiscoveryDeps]) -> str:
    """Inject runtime context for the discovery run."""
    inp = ctx.deps.pipeline_input
    return (
        f"# Product: {inp.product} (version {inp.version})\n"
        f"# Workspace: {ctx.deps.workspace_dir}\n"
        "Capture a small, concrete discovery set that a planning agent can turn "
        "into an execution plan."
    )


@discovery_agent.tool
async def list_notes(ctx: RunContext[DiscoveryDeps]) -> str:
    """List the discovery notes collected so far."""
    notes = ctx.deps.notes
    if not notes:
        return "No discovery notes yet."
    lines = [f"Total discovery notes: {len(notes)}"]
    for note in sorted(notes.values(), key=lambda item: item.id):
        lines.append(f"  [{note.importance}] {note.id}: {note.area}")
    return "\n".join(lines)


@discovery_agent.tool
async def record_note(
    ctx: RunContext[DiscoveryDeps],
    id: str,
    area: str,
    summary: str,
    importance: Literal["low", "medium", "high"],
    suggested_owner: str,
    open_question: str | None = None,
) -> str:
    """Create or update a discovery note for the planning handoff."""
    ctx.deps.notes[id] = DiscoveryNote(
        id=id,
        area=area,
        summary=summary,
        importance=importance,
        suggested_owner=suggested_owner,
        open_question=open_question,
    )
    return f"Recorded discovery note '{id}'"


__all__ = ["DiscoveryDeps", "discovery_agent"]
