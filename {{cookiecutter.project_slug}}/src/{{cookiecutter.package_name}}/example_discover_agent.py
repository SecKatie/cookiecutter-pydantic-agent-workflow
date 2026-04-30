from __future__ import annotations

from dataclasses import dataclass, field

from pydantic import BaseModel, Field, model_validator
from pydantic_ai import Agent, ModelRetry, RunContext

from .capabilities import default_capabilities
from .config import get_model
from .dbos_runtime import DurableAgent
from .models.base_deps import BaseDeps
from .models.inputs import PipelineInput
from .toolsets.browsing import browsing_toolset
from .toolsets.repo import repo_toolset

DISCOVERY_SYSTEM_PROMPT = """\
You are the discovery agent for {{ cookiecutter.project_name }}.

# Mission
Break the work into concrete discovery notes that another agent can plan from.
Capture the most important workstreams, risks, or open questions for this run.

# Workflow
1. Identify 3-5 workstreams or investigation areas.
2. Use the browsing or repo tools when local source context would sharpen the handoff.
3. Use the discovery note tools to create and manage the final note list.
4. Make every note specific enough that a downstream planning agent can act on it.
5. Prefer a small, high-signal handoff over a long inventory.
6. When the note list is complete, summarize what you changed.
"""


class DiscoveryNote(BaseModel):
    id: str = Field(description='Short stable identifier, such as "scope-auth".')
    note: str = Field(description="Concrete note for the downstream planning agent.")


class DiscoveryResult(BaseModel):
    notes: list[DiscoveryNote] = Field(
        default_factory=list,
        min_length=1,
        description="Concrete discovery notes for the planning agent.",
    )

    @model_validator(mode="after")
    def require_unique_note_ids(self) -> DiscoveryResult:
        note_ids = [note.id for note in self.notes]
        if len(note_ids) != len(set(note_ids)):
            raise ValueError("Discovery note ids must be unique.")
        return self


@dataclass(kw_only=True)
class DiscoveryDeps(BaseDeps):
    """Dependencies available to the discovery agent and its toolsets."""

    pipeline_input: PipelineInput
    result: DiscoveryResult = field(default_factory=DiscoveryResult)

    def prompt_context(self) -> str:
        return (
            f"# Product: {self.pipeline_input.product} "
            f"(version {self.pipeline_input.version})\n"
            f"# Workspace: {self.workspace_dir}\n"
            "Capture a small, concrete discovery set that a planning agent can turn "
            "into an execution plan."
        )

    def list_notes(self) -> list[DiscoveryNote]:
        return sorted(self.result.notes, key=lambda note: note.id)

    def add_note(self, note_id: str, note: str) -> DiscoveryNote:
        if any(existing.id == note_id for existing in self.result.notes):
            raise ModelRetry(f"Discovery note {note_id!r} already exists.")
        discovery_note = DiscoveryNote(id=note_id, note=note)
        self.result.notes.append(discovery_note)
        return discovery_note

    def replace_note(self, note_id: str, note: str) -> DiscoveryNote:
        for index, existing in enumerate(self.result.notes):
            if existing.id == note_id:
                updated_note = DiscoveryNote(id=note_id, note=note)
                self.result.notes[index] = updated_note
                return updated_note
        raise ModelRetry(f"Discovery note {note_id!r} does not exist.")

    def delete_note(self, note_id: str) -> str:
        for index, note in enumerate(self.result.notes):
            if note.id == note_id:
                del self.result.notes[index]
                return f"Deleted discovery note {note_id}."
        raise ModelRetry(f"Discovery note {note_id!r} does not exist.")


discovery_agent = Agent(
    get_model(),
    name="example-discovery",
    deps_type=DiscoveryDeps,
    instructions=DISCOVERY_SYSTEM_PROMPT,
    toolsets=[browsing_toolset, repo_toolset],
    capabilities=[default_capabilities],
)


@discovery_agent.instructions
def inject_discovery_context(ctx: RunContext[DiscoveryDeps]) -> str:
    """Inject runtime context for the discovery run."""
    return ctx.deps.prompt_context()


@discovery_agent.tool
def add_discovery_note(
    ctx: RunContext[DiscoveryDeps],
    note_id: str,
    note: str,
) -> DiscoveryNote:
    """Add a new discovery note to the in-memory handoff."""
    return ctx.deps.add_note(note_id, note)


@discovery_agent.tool
def list_discovery_notes(ctx: RunContext[DiscoveryDeps]) -> list[DiscoveryNote]:
    """List the current discovery notes."""
    return ctx.deps.list_notes()


@discovery_agent.tool
def replace_discovery_note(
    ctx: RunContext[DiscoveryDeps],
    note_id: str,
    note: str,
) -> DiscoveryNote:
    """Replace the text for an existing discovery note id."""
    return ctx.deps.replace_note(note_id, note)


@discovery_agent.tool
def delete_discovery_note(ctx: RunContext[DiscoveryDeps], note_id: str) -> str:
    """Delete a discovery note by id."""
    return ctx.deps.delete_note(note_id)


durable_discovery_agent = DurableAgent(discovery_agent)


__all__ = [
    "DISCOVERY_SYSTEM_PROMPT",
    "DiscoveryDeps",
    "DiscoveryNote",
    "DiscoveryResult",
    "discovery_agent",
    "durable_discovery_agent",
]
