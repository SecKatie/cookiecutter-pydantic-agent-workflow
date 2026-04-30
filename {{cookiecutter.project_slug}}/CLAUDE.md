# {{ cookiecutter.project_name }}

Pydantic AI agent pipeline. Follow these conventions when adding or modifying code.

## Working Rules

- Start from the live code, not from this file alone. Inspect the current agent, stage, toolset, and model boundaries before editing.
- Keep changes narrow. Extend the existing pattern first, and introduce new abstractions only when a second real consumer needs them.
- Prefer typed data flow. Use Pydantic models for inputs, handoffs, outputs, and persisted artifacts.
- Keep side effects visible. Any repo mutation, network call, upload, issue update, or publication path needs an explicit home and test coverage.
- Render or test the generated project before trusting template changes. The raw template contains Cookiecutter placeholders.

## Architecture

- **Agents are module-level singletons** in `src/{{ cookiecutter.package_name }}/agents/`. Create the `Agent(...)` instance at module scope, not inside functions. Import directly: `from {{ cookiecutter.package_name }}.agents.discovery_agent import discovery_agent`.
- **Start local, extract on second use**. If a deps dataclass, output model, helper model, or tool is only used by one agent, define it in that agent's module. Promote it into `models/` or `toolsets/` only when another agent or stage needs it.
- **Typed output for agent results**. Agents should return structured results through `output_type=...` Pydantic models. Keep deps for injected context, clients, and tool-accessible run state, not as the primary result channel.
- **Stages are plain async functions** in `src/{{ cookiecutter.package_name }}/stages/`. Stages orchestrate agents and external steps with typed inputs and outputs. Do not hide orchestration inside an agent module.
- **The generated example is multi-agent**. `discovery_agent` produces shared `DiscoveryNote` models, `planning_agent` consumes them, and `stages/example.py` orchestrates the handoff with `run_agent(...)`.
- **DBOS durable execution is the default**. `{{ cookiecutter.cli_name }} run` and `{{ cookiecutter.cli_name }} example` enqueue DBOS workflows backed by local SQLite.
- **Stable agent names are required for durability**. Durable agents must have a stable non-empty `name=` in their `Agent(...)` constructor. Use that same name in `agent_workflow_id(...)`.

## Extension Workflow

When adding a new capability, follow this order:

1. Decide whether the work is a new stage, a new agent inside an existing stage, or a tool/model extension for an existing agent.
2. Create or update the stage function first. The stage should make the control flow obvious.
3. Add the agent module with its agent singleton, deps dataclass, output model, instructions, and agent-local tools.
4. Put cross-agent handoff models in `models/` only when another agent or stage consumes them.
5. Put reusable tools in `toolsets/` only when multiple agents need the same behavior.
6. Wire durable runs through `run_agent(..., durable_workflow_id=agent_workflow_id(...))`.
7. Add focused tests for the new boundary: model validation, stage orchestration, tool behavior, workflow IDs, and CLI wiring as applicable.
8. Update `README.md`, `CLAUDE.md`, and `AGENTS.md` when the extension changes how future users should build on the project.

## Agent Pattern

Use this shape for new agents:

```python
from dataclasses import dataclass

from pydantic import BaseModel, Field
from pydantic_ai import Agent, RunContext

from ..config import get_model


@dataclass
class ReviewDeps:
    product: str
    sources: list[str]


class ReviewFinding(BaseModel):
    id: str
    summary: str
    severity: str


class ReviewOutput(BaseModel):
    findings: list[ReviewFinding] = Field(default_factory=list)


review_agent: Agent[ReviewDeps, ReviewOutput] = Agent(
    get_model(),
    name="review",
    deps_type=ReviewDeps,
    output_type=ReviewOutput,
    instructions="Review the provided sources and return typed findings.",
)


@review_agent.instructions
def inject_context(ctx: RunContext[ReviewDeps]) -> str:
    return f"# Product: {ctx.deps.product}\n# Sources: {ctx.deps.sources}"
```

Keep the prompt passed to `agent.run()` simple, for example `"Review these sources."` Static behavior belongs in `instructions=...`; runtime context belongs in `@agent.instructions`.

## Toolsets

Use three tiers:

| Tool kind | Where it lives | When to use it |
|-----------|----------------|----------------|
| Base toolset | `FunctionToolset[object]` with `@toolset.tool_plain` | Deps-free behavior any agent can use |
| Shared deps-aware toolset | `FunctionToolset[DepsType]` with `@toolset.tool` | Multiple agents share the same deps-aware behavior |
| Agent-specific tool | `@agent.tool` in `agents/<agent_name>.py` | The default for behavior owned by one agent |

Update `tool_profiles.py` whenever you add tools:

- `PURE_RECORD` for in-memory run state.
- `READ_ONLY` for local reads.
- `SIDE_EFFECTING` for repo changes, network calls, publication, upload, or anything externally visible.

## Extraction Guide

| If this code is... | Put it in... | Guidance |
|--------------------|--------------|----------|
| Used by one agent only | `agents/<agent_name>.py` | Keep ownership local |
| Used by another agent or a stage | `models/` | Shared types and contracts belong here |
| A deps-aware tool reused by multiple agents | `toolsets/` | Shared capability, no longer agent-private |
| Deps-agnostic and broadly useful | Base `FunctionToolset[object]` | Reusable from the start |

Do not extract for neatness alone. Extract when another consumer needs the code.

Example promotion:

```text
agents/research_agent.py
  - research_agent
  - ResearchDeps
  - SourceNote
  - @research_agent.tool fetch_repo_file
```

After `review_agent` also needs `SourceNote` and the same lookup behavior:

```text
models/source_note.py
  - SourceNote

toolsets/repo_tools.py
  - fetch_repo_file_toolset

agents/research_agent.py
  - research_agent
  - ResearchDeps

agents/review_agent.py
  - review_agent
  - ReviewDeps
```

Keep `ResearchDeps` local unless another consumer needs that exact deps shape.

## Multi-Agent Handoffs

- Keep each agent's deps dataclass in that agent's module unless another consumer needs the same deps shape.
- Move handoff models into `models/` only when they cross an agent or stage boundary.
- The generated example uses `models/example_workflow.py` because both `discovery_agent` and `planning_agent` depend on the same handoff types.
- Build agent-to-agent orchestration in `stages/`, not inside an agent module.
- Validate handoffs in the stage. For example, check duplicate IDs and references to unknown source items before returning the stage result.

## Durable Workflows

- Configure and launch DBOS from the runtime entry path, not at import time.
- Keep DBOS workflow functions deterministic. Freshness checks, network calls, uploads, repo resets, file reads, and publication belong in DBOS steps or DBOSAgent-managed tool/model steps.
- Use `workflow_ids.py` to derive run, stage, and agent workflow IDs from stable inputs. Do not invent ad hoc IDs in stages.
- `durable_workflows.py` owns serializable request/result models and queue entry points.
- `durable_runtime.py` owns DBOS configuration, launch, queue concurrency, and agent wrapper registration.
- Queue concurrency remains `1` for the local SQLite default. Do not raise it without revisiting database/write assumptions.
- Use `pipeline.run_agent(...)` for agent execution. It creates fresh deps per retry, enters the agent's async context for MCP lifecycle, returns the typed output, and switches to `DBOSAgent` when `durable_workflow_id` is set.

## Artifacts and Telemetry

- Use `output.py` for pipeline artifacts: atomic YAML writes, Pydantic validation on load, and stage prerequisite checks.
- Telemetry is local-first. `telemetry.py` configures Logfire with `send_to_logfire=False` and exports traces only when `OTEL_EXPORTER_OTLP_ENDPOINT` is set.
- Prompt/tool content is excluded from telemetry unless `{{ cookiecutter.package_name | upper }}_TELEMETRY_INCLUDE_CONTENT=true`.

## MCP Toolsets

- Use `tool_prefix` on every `FilteredMCPServerStdio` to avoid collisions across servers.
- `allowed` values use base tool names without the prefix. If the tool is exposed as `jira_get_jira_issue`, the allowlist entry is `get_jira_issue`.
- Keep MCP server instances at module scope in `toolsets/mcp.py` so agents can reuse the assembled toolsets cleanly.
- Set `quiet=False` only when debugging MCP startup or stderr noise.
- Attach read-only toolsets directly, for example `toolsets=[..., readonly_mcp_toolset]`.
- Wrap write-capable toolsets with approval, for example `toolsets=[write_mcp_toolset.approval_required()]`.

## Package Layout

```text
src/{{ cookiecutter.package_name }}/
|-- cli.py              # Click CLI, one subcommand per stage plus `run`
|-- config.py           # Settings, Vertex AI config, get_model(), get_flash_model()
|-- pipeline.py         # run_with_retries(), DBOS-aware run_agent()
|-- durable_runtime.py  # DBOS setup, queue, and durable agent wrappers
|-- durable_workflows.py # Serializable DBOS workflow entry points
|-- workflow_ids.py     # Stable run, stage, and agent workflow IDs
|-- telemetry.py        # Local Logfire/OpenTelemetry setup
|-- output.py           # Atomic YAML artifacts and prerequisite checks
|-- tool_profiles.py    # Tool side-effect classifications
|-- capabilities.py     # ToolLogging plus default capabilities
|-- agents/             # One file per agent, plus agent-private deps/models/tools
|-- models/             # Shared pipeline inputs and cross-agent domain models
|-- toolsets/           # Browsing, repo, shared, and MCP toolsets
`-- stages/             # One file per stage, plain async functions
```

## Commands

```bash
uv run {{ cookiecutter.cli_name }} --help
uv run {{ cookiecutter.cli_name }} run --product "Example" --version "1.0"
make check
uv run basedpyright
uv run ruff check .
uv run ruff format .
uv run pytest
uv run pytest -m integration
```
