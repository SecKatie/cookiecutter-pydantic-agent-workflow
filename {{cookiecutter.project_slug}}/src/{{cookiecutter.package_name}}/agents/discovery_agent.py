from __future__ import annotations

from dataclasses import dataclass

from pydantic_ai import Agent, RunContext

from ..capabilities import default_capabilities
from ..config import get_model
from ..models.base_deps import BaseDeps
from ..models.example_workflow import DiscoveryOutput
from ..models.inputs import PipelineInput
from ..toolsets.browsing import browsing_toolset
from ..toolsets.repo import repo_toolset


@dataclass
class DiscoveryDeps(BaseDeps):
    # Read-only inputs
    pipeline_input: PipelineInput


SYSTEM_PROMPT = """\
You are the discovery agent for {{ cookiecutter.project_name }}.

# Mission
Break the work into concrete discovery notes that another agent can plan from.
Capture the most important workstreams, risks, or open questions for this run.

# Workflow
1. Identify 3-5 workstreams or investigation areas.
2. Use the browsing or repo tools when local source context would sharpen the handoff.
3. Return the discovery notes as the final structured output.
4. Make every note specific enough that a downstream planning agent can act on it.
5. Prefer a small, high-signal handoff over a long inventory.

# Discovery Note Fields
- id: short stable identifier such as "scope-auth"
- area: concise workstream or problem area
- summary: what matters and why it matters
- importance: low | medium | high
- suggested_owner: likely owner for follow-up work
- open_question: optional unresolved question that should shape planning
"""

discovery_agent: Agent[DiscoveryDeps, DiscoveryOutput] = Agent(
    get_model(),
    name="example-discovery",
    deps_type=DiscoveryDeps,
    output_type=DiscoveryOutput,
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


__all__ = ["DiscoveryDeps", "discovery_agent"]
