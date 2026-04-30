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
guidance. Start there when adding agents, workflow functions, toolsets, durable workflows,
or artifact contracts.

## Project Structure

```
src/{{ cookiecutter.package_name }}/
├── cli.py              # Click CLI entry points
├── config.py           # Vertex AI settings and model configuration
├── dbos_runtime.py     # DBOS setup and durable agent wrappers
├── workflows.py        # Durable wrapper around the editable workflow
├── telemetry.py        # Local Logfire/OpenTelemetry setup
├── output.py           # Atomic YAML artifacts and prereq validation
├── capabilities.py     # Context management
├── example_discover_agent.py # Discovery prompt, deps, agent, and output
├── example_planner_agent.py  # Planner prompt, deps, agent, and output
├── example_models.py   # Example workflow result model
├── example_workflow.py # Example workflow functions users customize
├── agents/             # Compatibility exports for the example agents
├── models/             # Shared pipeline inputs and cross-agent domain models
├── toolsets/           # Base and shared FunctionToolsets plus MCP wrappers
└── stages/             # Compatibility exports for workflow helpers
```

## Example Workflow

The files you are expected to edit are centralized at the package root:

```text
example_models.py              # Workflow result model
example_discover_agent.py      # Discovery prompt, deps, agent, and output
example_planner_agent.py       # Planner prompt, deps, agent, and output
example_workflow.py            # Custom workflow functions and agent handoffs
```

Framework plumbing stays outside those files:

- `workflows.py` wraps the custom workflow with DBOS durable execution and telemetry.
- `dbos_runtime.py` configures DBOS, derives durable IDs, and exposes `run_agent(...)`.
- `telemetry.py`, `output.py`, and `toolsets/` provide reusable framework helpers.

The generated example is intentionally multi-agent and demonstrates the core
typed-output rules in real code:

- `DiscoveryDeps`, `DiscoveryNote`, and `DiscoveryOutput` live in
  `example_discover_agent.py` beside the discovery prompt and agent.
- `PlanningDeps`, `PlanItem`, and `PlanningOutput` live in
  `example_planner_agent.py` beside the planner prompt, validator, and agent.
- `DiscoveryOutput` and `PlanningOutput` are typed `output_type` models, so
  agent results are returned explicitly instead of being inferred from mutable
  deps.
- `discover(...)`, `plan(...)`, `build_result(...)`, and
  `run_custom_workflow(...)` in `example_workflow.py` are the functions to
  replace when making the template do your real work.

## Workspace-Aware Toolsets

The template ships local browse and repository toolsets that resolve paths
relative to a workspace root:

- `BaseDeps.workspace_dir` is the shared contract for toolsets that need local filesystem context.
- `PipelineInput.workspace_dir` lets workflow functions and CLIs pass that workspace through explicitly.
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
`{{ cookiecutter.package_name | upper }}_APP_DIR`.

- `dbos_runtime.py` configures DBOS once and wraps module-level agents with `DBOSAgent`.
- `dbos_runtime.run_workflow(...)` owns deterministic workflow IDs and DBOS launch.
- `workflows.py` owns telemetry spans and `@DBOS.workflow()` entry points.
- `example_workflow.py` owns the plain custom workflow functions that call agents through `run_agent(...)`.
- CLI commands call workflow-specific helpers such as `run_example_pipeline_sync(...)`; DBOS launch and workflow IDs stay out of the command function.
- `dbos_runtime.run_agent(..., run_id=...)` runs through `DBOSAgent`, derives a durable agent workflow ID from the run ID and stable agent name, and returns the typed agent output.

When adding non-agent external effects, put them behind DBOS steps and keep
workflow functions deterministic.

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
loads through Pydantic validation, and gives workflow functions a consistent
prerequisite check before reading prior outputs.

Attach `side_effect_profile` metadata where the tool is declared:

- `pure-record` for tools that only inspect or update in-memory run state.
- `read-only` for local reads.
- `side-effecting` for repo changes, network calls, publication, upload, or anything externally visible.

## Adding a New Agent

Start local. Extract on second use.

1. Add or update the agent singleton in `example_discover_agent.py` or `example_planner_agent.py`.
2. Put that agent's deps dataclass and output model in the same agent file.
3. Keep helper models local too, unless another agent or workflow function consumes them.
4. Promote types into `models/` only when they become shared framework contracts.
5. Promote tools into `toolsets/` only when another agent reuses them.
6. Keep `toolsets/` for base tools (`FunctionToolset[object]`) and genuinely shared toolsets.
7. Orchestrate agent handoffs in `example_workflow.py`; the CLI already runs through `workflows.py`.
8. Call agents directly from the custom workflow path with `run_agent(...)`. Use `@DBOS.step()` in framework plumbing for non-agent external effects.

## Extraction Guide

| If this code is... | Keep it in... | Why |
|--------------------|---------------|-----|
| Used by one example agent only | `example_discover_agent.py` or `example_planner_agent.py` | Preserve ownership and local context |
| Used by the whole example workflow | `example_models.py` | Keep workflow-level result contracts easy to find |
| Used by another workflow or framework helper | `models/` | It is now a shared contract |
| A deps-aware tool reused by multiple agents | `toolsets/` | It is now a shared capability |
| Deps-agnostic and broadly useful | Base `FunctionToolset[object]` | Any agent can use it safely |

Do not extract just for tidiness. Extract when another consumer actually needs the code.

## Extraction Example

Start here:

```text
example_discover_agent.py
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

example_discover_agent.py
  - research_agent
  - ResearchDeps

example_planner_agent.py
  - review_agent
  - ReviewDeps
```

`ResearchDeps` stays with `research_agent` unless another consumer needs that exact deps shape.

## License

Apache-2.0. See `LICENSE`.
