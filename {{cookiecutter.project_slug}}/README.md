# {{ cookiecutter.project_name }}

{{ cookiecutter.description }}

## Quickstart

```bash
# Copy and configure environment
cp .env.example .env
# Edit .env with your Vertex AI configuration

# Install dependencies
uv sync

# Run the CLI
uv run {{ cookiecutter.cli_name }} --help

# Run the example multi-agent pipeline with DBOS durable execution
uv run {{ cookiecutter.cli_name }} run --product "Example" --version "1.0" --workspace-dir .
```

## Configuration

Configuration is managed via environment variables (or a `.env` file). See `.env.example` for all available settings.

| Variable | Description | Default |
|----------|-------------|---------|
| `{{ cookiecutter.package_name | upper }}_MODEL_NAME` | Primary model | `claude-opus-4-6` |
| `{{ cookiecutter.package_name | upper }}_FLASH_MODEL_NAME` | Fast/cheap model | `claude-sonnet-4-6` |
| `{{ cookiecutter.package_name | upper }}_VERTEX_PROJECT_ID` | GCP project ID for Vertex AI | — |
| `{{ cookiecutter.package_name | upper }}_VERTEX_REGION` | Vertex AI region | `global` |
| `{{ cookiecutter.package_name | upper }}_APP_DIR` | Data directory | `~/.{{ cookiecutter.package_name }}` |
| `{{ cookiecutter.package_name | upper }}_DBOS_DATABASE_PATH` | DBOS SQLite database path | `{{ cookiecutter.package_name | upper }}_APP_DIR/dbos.sqlite` |
| `{{ cookiecutter.package_name | upper }}_DBOS_RUN_ADMIN_SERVER` | Start DBOS admin server | `true` |
| `{{ cookiecutter.package_name | upper }}_DBOS_QUEUE_CONCURRENCY` | Durable run queue concurrency | `1` |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | Optional local OTLP trace endpoint | — |
| `OTEL_SERVICE_NAME` | OpenTelemetry service name | `{{ cookiecutter.project_slug }}-local` |
| `{{ cookiecutter.package_name | upper }}_TELEMETRY_INCLUDE_CONTENT` | Include prompt/tool content in telemetry | `false` |

## Development

```bash
make lint        # Run ruff linter
make format      # Auto-format with ruff
make typecheck   # Run basedpyright
make test        # Run unit tests
make check       # Run lint + typecheck + test
```

## Extension Guidance

Generated projects include `AGENTS.md` and `CLAUDE.md` with the same coding-agent
guidance. Start there when adding agents, stages, toolsets, durable workflows,
or artifact contracts.

## Project Structure

```
src/{{ cookiecutter.package_name }}/
├── cli.py              # Click CLI entry points
├── config.py           # Vertex AI settings and model configuration
├── pipeline.py         # run_with_retries, run_agent helpers
├── durable_runtime.py  # DBOS setup, queue, and durable agent wrappers
├── durable_workflows.py # DBOS workflow entry points for the pipeline
├── workflow_ids.py     # Stable run, stage, and agent workflow IDs
├── telemetry.py        # Local Logfire/OpenTelemetry setup
├── output.py           # Atomic YAML artifacts and prereq validation
├── tool_profiles.py    # Tool side-effect classifications
├── capabilities.py     # Tool logging, context management
├── agents/             # One module per agent; default home for agent-local deps/models/tools
├── models/             # Shared pipeline inputs and cross-agent domain models
├── toolsets/           # Base and shared FunctionToolsets plus MCP wrappers
└── stages/             # Pipeline stage functions
```

## Example Workflow

The generated example is intentionally multi-agent:

```text
agents/discovery_agent.py      # First pass: collects discovery notes
agents/planning_agent.py       # Second pass: turns notes into plan items
models/example_workflow.py     # Shared handoff models used by both agents
stages/example.py              # Orchestrates the two-agent workflow
```

This demonstrates the core extraction and output rules in real code:

- `DiscoveryDeps` stays local to `discovery_agent.py`.
- `PlanningDeps` stays local to `planning_agent.py`.
- `DiscoveryOutput` and `PlanningOutput` are typed `output_type` models, so
  agent results are returned explicitly instead of being inferred from mutable
  deps.
- `DiscoveryNote` and `PlanItem` live in `models/` because they cross the agent
  boundary.

## Workspace-Aware Toolsets

The template ships local browse and repository toolsets that resolve paths
relative to a workspace root:

- `BaseDeps.workspace_dir` is the shared contract for toolsets that need local filesystem context.
- `PipelineInput.workspace_dir` lets stages and CLIs pass that workspace through explicitly.
- `browsing_toolset` resolves `read_file`, `list_directory`, `find_files`, and `search_code` paths relative to the workspace.
- `repo_toolset` clones repositories into that same workspace and can list refs or switch checkouts later in the run.

## Exposing MCP Tools

The template ships `FilteredMCPServerStdio` for MCP servers that need two extra
controls before they are exposed to agents:

- `allowed=frozenset({...})` limits the tool surface area.
- `quiet=True` suppresses noisy MCP stderr in normal runs.

Define MCP servers at module scope in `src/{{ cookiecutter.package_name }}/toolsets/mcp.py`,
then export either a single server or a `CombinedToolset` that groups several
read-only servers together.

```python
import os
from pathlib import Path

from pydantic_ai.toolsets.combined import CombinedToolset

from {{ cookiecutter.package_name }}.toolsets import FilteredMCPServerStdio

_ENV = dict(os.environ)
_HOME = Path.home()

_jira_read_server = FilteredMCPServerStdio(
    command="uv",
    args=[
        "run",
        "--with",
        "jira>=3.10.0",
        f"{_HOME}/.helix/jira-mcp-server/server.py",
    ],
    tool_prefix="jira",
    env=_ENV,
    allowed=frozenset(
        {
            "get_jira_issue",
            "search_jira_issues",
            "get_jira_comments",
        }
    ),
)

_jira_write_server = FilteredMCPServerStdio(
    command="uv",
    args=[
        "run",
        "--with",
        "jira>=3.10.0",
        f"{_HOME}/.helix/jira-mcp-server/server.py",
    ],
    tool_prefix="jira",
    env=_ENV,
    allowed=frozenset({"create_jira_issue"}),
)

readonly_mcp_toolset: CombinedToolset[object] = CombinedToolset(
    toolsets=[_jira_read_server]
)
write_mcp_toolset: FilteredMCPServerStdio = _jira_write_server
```

Attach the exported toolset directly to read-only agents. For write-capable MCP
tools, require approval at the agent boundary instead of exposing them raw.

```python
from pydantic_ai import Agent

from {{ cookiecutter.package_name }}.toolsets.browsing import browsing_toolset
from {{ cookiecutter.package_name }}.toolsets.mcp import (
    readonly_mcp_toolset,
    write_mcp_toolset,
)

research_agent = Agent(
    ...,
    toolsets=[browsing_toolset, readonly_mcp_toolset],
)

filing_agent = Agent(
    ...,
    toolsets=[write_mcp_toolset.approval_required()],
)
```

- `tool_prefix` keeps tool names unique across servers. A Jira server with
  `tool_prefix="jira"` exposes `jira_get_jira_issue`.
- `allowed` entries use the base tool names without the prefix. Allow
  `"get_jira_issue"`, not `"jira_get_jira_issue"`.
- Leave `quiet=True` in normal use. Set `quiet=False` only while debugging MCP
  startup or stderr output.

## Durable Execution

`run` and `example` use DBOS. DBOS stores workflow state in local SQLite under
`{{ cookiecutter.package_name | upper }}_APP_DIR` and serializes queued runs with concurrency `1`.

- `durable_workflows.py` owns serializable request/result models and DBOS workflow entry points.
- `durable_runtime.py` configures DBOS once, launches it, and wraps module-level agents with `DBOSAgent`.
- `workflow_ids.py` derives deterministic run, stage, and agent workflow IDs from stable inputs.
- `pipeline.run_agent(..., durable_workflow_id=...)` uses DBOS for agent execution and returns the agent's typed output.

When adding real external effects, put them behind DBOS steps and keep workflow
functions deterministic.

## Local Telemetry

Telemetry is local-first. The generated project configures Logfire with
`send_to_logfire=False`; no hosted Logfire export is attempted. To view spans in
a local collector, set:

```bash
export OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4318
export OTEL_SERVICE_NAME={{ cookiecutter.project_slug }}-local
uv run {{ cookiecutter.cli_name }} run --product "Example" --version "1.0"
```

Prompt/tool content is excluded by default. Set
`{{ cookiecutter.package_name | upper }}_TELEMETRY_INCLUDE_CONTENT=true` only when the trace
collector is approved for sensitive content.

## Artifacts and Tool Safety

Use `output.py` for durable-compatible YAML artifacts. It writes atomically,
loads through Pydantic validation, and gives stages a consistent prerequisite
check before reading prior outputs.

Update `tool_profiles.py` whenever you add tools:

- `PURE_RECORD` for tools that only inspect or update in-memory run state.
- `READ_ONLY` for local reads.
- `SIDE_EFFECTING` for repo changes, network calls, publication, upload, or anything externally visible.

## Adding a New Agent

Start local. Extract on second use.

1. Create a new module in `agents/` and define the agent singleton there.
2. Put that agent's private deps dataclass, output model, and `@agent.tool` functions in the same module by default.
3. Keep helper models local too, unless another agent or stage consumes them.
4. Promote types into `models/` only when another agent or stage needs them.
5. Promote tools into `toolsets/` only when another agent reuses them.
6. Keep `toolsets/` for base tools (`FunctionToolset[object]`) and genuinely shared toolsets.
7. Orchestrate agent handoffs in `stages/`, then wire the stage into `cli.py`.
8. Give durable agents stable `name=` values and pass `durable_workflow_id` through `run_agent`.

## Extraction Guide

| If this code is... | Keep it in... | Why |
|--------------------|---------------|-----|
| Used by one agent only | `agents/<agent_name>.py` | Preserve ownership and local context |
| Used by another agent or a stage | `models/` | It is now a shared contract |
| A deps-aware tool reused by multiple agents | `toolsets/` | It is now a shared capability |
| Deps-agnostic and broadly useful | Base `FunctionToolset[object]` | Any agent can use it safely |

Do not extract just for tidiness. Extract when another consumer actually needs the code.

## Extraction Example

Start here:

```text
agents/research_agent.py
  - research_agent
  - ResearchDeps
  - SourceNote
  - @research_agent.tool fetch_repo_file
```

Later, `review_agent` also needs `SourceNote` and the same repo-file lookup behavior. Extract only the shared pieces:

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

`ResearchDeps` stays with `research_agent` unless another consumer needs that exact deps shape.

## License

Apache-2.0. See `LICENSE`.
