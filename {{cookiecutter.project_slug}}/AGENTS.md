# {{ cookiecutter.project_name }}

Pydantic AI agent pipeline. Follow these conventions when adding or modifying code.

## Working Rules

- Start from the live code, not from this file alone. Inspect the current agent, workflow, toolset, and model boundaries before editing.
- Keep changes narrow. Extend the existing pattern first, and introduce new abstractions only when a second real consumer needs them.
- Prefer typed data flow. Use Pydantic models for inputs, handoffs, and outputs.
- Keep side effects visible. Any repo mutation, network call, upload, issue update, or publication path needs an explicit home and test coverage.
- Render or test the generated project before trusting template changes. The raw template contains Cookiecutter placeholders.

## Architecture

- **Customize the generated behavior in `example_*.py` files**. `example_discover_agent.py`, `example_planner_agent.py`, and `example_workflow.py` are the user-facing extension surface.
- **Agents are module-level singletons**. In this scaffold, edit the example agents in `src/{{ cookiecutter.package_name }}/example_discover_agent.py` and `src/{{ cookiecutter.package_name }}/example_planner_agent.py`. Create `Agent(...)` instances at module scope, not inside functions.
- **Start local, extract on second use**. If a deps dataclass, output model, helper model, or tool is only used by one example agent, define it in that agent file. Promote it into `models/` or `toolsets/` only when another workflow or framework helper needs it.
- **Typed state for agent results**. Agents should manage structured run state through Pydantic models on deps and agent-local tools. Keep final chat output for summaries, not as the primary result channel.
- **Custom workflow behavior lives in `example_workflow`** — a `@DBOS.workflow()`-decorated function in `src/{{ cookiecutter.package_name }}/example_workflow.py`. It orchestrates agents and `@DBOS.step()` calls with typed inputs and outputs. Do not hide orchestration inside an agent module.
- **Remote workflow calls go through the A2A orchestrator**. `a2a.py` exposes `workflow_orchestrator_agent`, whose tools call the full durable `example_workflow(...)` or the separate `discover(...)` and `plan(...)` phases. Keep remote callers at these workflow/phase boundaries before exposing lower-level agents.
- **The generated example is multi-agent**. `discovery_agent` produces `DiscoveryNote` models, `planning_agent` consumes them, and `example_workflow(pipeline_input)` orchestrates the handoff after the CLI launches DBOS.
- **DBOS durable execution is the default**. `{{ cookiecutter.cli_name }} run` and `{{ cookiecutter.cli_name }} example` call DBOS workflows backed by local SQLite.
- **Stable agent names are required for durability**. Durable agents must have a stable non-empty `name=` in their `Agent(...)` constructor. The wrapped `DurableAgent` uses that name when registering the agent's `@DBOS.workflow`.

## Extension Workflow

When adding a new capability, follow this order:

1. Decide whether the work is a new workflow function, a new agent inside the example workflow, or a tool/model extension for an existing agent.
2. Create or update the helper async function (or the `@DBOS.workflow()`-decorated `example_workflow` itself) in `example_workflow.py` first. The control flow should be obvious.
3. Add or update the agent singleton, deps dataclass, output model, instructions, and agent-local tools in the relevant agent file.
4. Put cross-agent handoff models in `models/` only when another workflow or framework helper consumes them.
5. Put reusable tools in `toolsets/` only when multiple agents need the same behavior.
6. Wrap the underlying `Agent` with `DurableAgent(agent)` at the bottom of the agent module, and call it from the workflow as `await durable_<name>_agent.run(prompt, deps=deps, usage_limits=default_agent_usage_limits())`. Put non-agent durable external work in separate `@DBOS.step()` functions.
7. Add focused tests for the new boundary: model validation, workflow orchestration, tool behavior, durable run IDs, and CLI wiring as applicable.
8. Update `README.md`, `CLAUDE.md`, and `AGENTS.md` when the extension changes how future users should build on the project.

## Agent Pattern

Use this shape for new agents:

```python
from dataclasses import dataclass, field

from pydantic import BaseModel
from pydantic_ai import Agent, RunContext

from ..config import get_model


class ReviewFinding(BaseModel):
    id: str
    summary: str
    severity: str


@dataclass(kw_only=True)
class ReviewDeps:
    product: str
    sources: list[str]
    findings: list[ReviewFinding] = field(default_factory=list)


review_agent = Agent(
    get_model(),
    name="review",
    deps_type=ReviewDeps,
    instructions="Review the provided sources and manage findings with tools.",
)


@review_agent.instructions
def inject_context(ctx: RunContext[ReviewDeps]) -> str:
    return f"# Product: {ctx.deps.product}\n# Sources: {ctx.deps.sources}"


@review_agent.tool
def add_finding(ctx: RunContext[ReviewDeps], finding: ReviewFinding) -> ReviewFinding:
    ctx.deps.findings.append(finding)
    return finding


durable_review_agent = DurableAgent(review_agent)
```

Wrap the underlying `Agent` with `DurableAgent(...)` at the **bottom** of the agent module, after all `@agent.tool` and `@agent.instructions` decorators. The workflow imports the `durable_*_agent` and calls it directly: `await durable_review_agent.run("Review these sources.", deps=deps, usage_limits=default_agent_usage_limits())`. Static behavior belongs in `instructions=...`; runtime context belongs in `@agent.instructions`.

## Toolsets

Use three tiers:

| Tool kind | Where it lives | When to use it |
|-----------|----------------|----------------|
| Base toolset | `FunctionToolset[object]` with `@toolset.tool_plain` | Deps-free behavior any agent can use |
| Shared deps-aware toolset | `FunctionToolset[DepsType]` with `@toolset.tool` | Multiple agents share the same deps-aware behavior |
| Agent-specific tool | `@agent.tool` in the relevant `example_*_agent.py` file | The default for behavior owned by one example agent |

Attach `side_effect_profile` metadata where the tool is declared:

- `pure-record` for in-memory run state.
- `read-only` for local reads.
- `side-effecting` for repo changes, network calls, publication, upload, or anything externally visible.

## Extraction Guide

| If this code is... | Put it in... | Guidance |
|--------------------|--------------|----------|
| Used by one example agent only | `example_discover_agent.py` or `example_planner_agent.py` | Keep ownership local |
| Used by the whole example workflow | `example_workflow.py` | Keep workflow-level behavior and result contracts together |
| Used by another workflow or framework helper | `models/` | Shared types and contracts belong here |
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
- Move handoff models into `models/` only when they cross the example workflow boundary.
- The generated example keeps each agent's deps and output models beside that agent.
- Build agent-to-agent orchestration in `example_workflow.py`, not inside an agent module.
- Validate handoffs in the workflow helper. For example, check duplicate IDs and references to unknown source items before returning the result.

## Durable Workflows

- Configure and launch DBOS from the runtime entry path, not at import time.
- Keep DBOS workflow functions deterministic. Freshness checks, network calls, uploads, repo resets, file reads, and publication belong in DBOS steps or DBOSAgent-managed tool/model steps.
- `example_workflow.py` owns the custom `@DBOS.workflow()` function `example_workflow` and any `@DBOS.step()` helpers it calls (e.g., `persist_result`).
- `dbos_runtime.py` configures DBOS at module load and exposes `DurableAgent` plus `default_agent_usage_limits`.
- `cli.py` calls `DBOS.launch()` once at module load; CLI commands build the typed input and call `await example_workflow(pipeline_input)` (wrapped with `asyncio.run` at the click boundary).
- Call durable agents directly from workflows: `await durable_<name>_agent.run(prompt, deps=deps, usage_limits=default_agent_usage_limits())`. The agent module wraps `Agent(...)` with `DurableAgent(...)` at module load, so its `@DBOS.workflow` is registered before `DBOS.launch()`.

## Agent2Agent Endpoint

- `a2a.py` owns the ASGI app exposed by `{{ cookiecutter.cli_name }} serve-a2a`.
- `serve-a2a --public-url` controls the URL advertised in the A2A agent card. Keep it aligned with the URL clients actually use, especially when not serving on `localhost:8000`.
- Keep the server-facing orchestrator thin. Its tools should translate remote requests into typed workflow inputs, then call `example_workflow(...)`, `discover(...)`, or `plan(...)`.
- The planning tool should accept the typed `DiscoveryResult` returned by the discovery tool so remote callers can run the phases separately without learning internal deps classes.
- Do not expose `discovery_agent` or `planning_agent` directly until their deps and output contracts are intentionally promoted into a remote API.
- Test the orchestrator tool and CLI server wiring without calling a live model.

## Telemetry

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
|-- cli.py              # Click CLI entry points
|-- config.py           # Settings, Vertex AI config, get_model(), get_flash_model()
|-- a2a.py              # Agent2Agent workflow orchestrator endpoint
|-- dbos_runtime.py     # DBOS setup and durable agent wrappers
|-- telemetry.py        # Local Logfire/OpenTelemetry setup
|-- capabilities.py     # Default context-management capabilities
|-- example_discover_agent.py # Discovery prompt, deps, agent, and output
|-- example_planner_agent.py  # Planner prompt, deps, agent, and output
|-- example_workflow.py # `example_workflow` function users customize
|-- agents/             # Compatibility exports for the example agents
|-- models/             # Shared pipeline inputs and cross-agent domain models
`-- toolsets/           # Browsing, repo, shared, and MCP toolsets
```

## Commands

```bash
uv run {{ cookiecutter.cli_name }} --help
uv run {{ cookiecutter.cli_name }} run --product "Example" --version "1.0"
uv run {{ cookiecutter.cli_name }} serve-a2a --host 127.0.0.1 --port 8000
make check
uv run basedpyright
uv run ruff check .
uv run ruff format .
uv run pytest
uv run pytest -m integration
```
