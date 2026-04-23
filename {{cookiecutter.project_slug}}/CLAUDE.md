# {{ cookiecutter.project_name }}

Pydantic AI agent pipeline. Follow these conventions when adding or modifying code.

## Architecture

- **Agents are module-level singletons** in `src/{{ cookiecutter.package_name }}/agents/`. Create the `Agent(...)` instance at module scope, not inside functions. Import directly: `from {{ cookiecutter.package_name }}.agents.discovery_agent import discovery_agent`.
- **Start local, extract on second use** — if a deps dataclass, helper model, or tool is only used by one agent, define it in that agent's module. Promote it into `models/` or `toolsets/` only when another agent or stage needs it.
- **Progressive output via deps** — agents produce structured output by calling tools that write into mutable fields on the deps dataclass. Set `output_type=str` on agents. Collect results from `deps.notes`, `deps.plan_items`, etc. after `run_agent()` returns. Never use structured `output_type` for real output.
- **Three-tier toolsets**:
  1. Base (`FunctionToolset[object]` with `@toolset.tool_plain`) — universal, any agent
  2. Shared (`FunctionToolset[DepsType]` with `@toolset.tool`) — extract only when multiple agents share the same deps-aware tools
  3. Agent-specific (`@agent.tool`) — default for tools that belong to one agent
- **The generated example is multi-agent** — `discovery_agent` produces shared `DiscoveryNote` models, `planning_agent` consumes them, and `stages/example.py` orchestrates the handoff with `run_agent(...)`.
- **MCP exposure pattern** — define module-level `FilteredMCPServerStdio` instances in `toolsets/mcp.py`, keep allowlists inline at instantiation, and expose only assembled names such as `readonly_mcp_toolset` or `write_mcp_toolset`. Read-only MCP servers may be grouped with `CombinedToolset`; write-capable MCP servers must be wrapped with `.approval_required()` when attached to an agent.
- **Stages are plain async functions** in `src/{{ cookiecutter.package_name }}/stages/`. Typed inputs/outputs, no shared mutable context.
- **`run_agent` pattern** — always use `run_agent(agent, deps_factory, prompt, ...)` from `pipeline.py`. It creates fresh deps per retry, enters the agent's async context for MCP lifecycle, and returns deps (not the agent's return value).

## Extraction Guide

| If this code is... | Put it in... | Guidance |
|--------------------|--------------|----------|
| Used by one agent only | `agents/<agent_name>.py` | Default: keep ownership local |
| Used by another agent or a stage | `models/` | Shared types and contracts belong here |
| A deps-aware tool reused by multiple agents | `toolsets/` | Shared capability, no longer agent-private |
| Deps-agnostic and broadly useful | Base `FunctionToolset[object]` | Reusable from the start |

Do not extract for neatness alone. Extract when another consumer needs the code.

### Example Promotion

Before:

```text
agents/research_agent.py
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
  - ResearchDeps

agents/review_agent.py
  - ReviewDeps
```

Keep `ResearchDeps` local unless another consumer needs that exact deps shape.

## Instructions

- Static system prompt goes in the `instructions=` parameter of `Agent(...)`.
- Dynamic runtime context (product name, repo paths, checklist items) goes in an `@agent.instructions` decorated function in the same module.
- Keep the prompt passed to `agent.run()` simple (e.g., `"Analyze this product."`) — instructions carry the detail.

## Multi-Agent Handoffs

- Keep each agent's deps dataclass in that agent's module unless another consumer needs the same deps shape.
- Move handoff models into `models/` only when they cross an agent or stage boundary.
- The generated example uses `models/example_workflow.py` because both `discovery_agent` and `planning_agent` depend on the same handoff types.
- Build agent-to-agent orchestration in `stages/`, not inside an agent module.

## MCP Toolsets

- Use `tool_prefix` on every `FilteredMCPServerStdio` to avoid collisions across servers.
- `allowed` values use base tool names without the prefix. If the tool is exposed as `jira_get_jira_issue`, the allowlist entry is `get_jira_issue`.
- Keep MCP server instances at module scope in `toolsets/mcp.py` so agents can reuse the assembled toolsets cleanly.
- Set `quiet=False` only when debugging MCP startup or stderr noise.
- Read-only agent wiring example: `toolsets=[..., readonly_mcp_toolset]`.
- Write-capable agent wiring example: `toolsets=[write_mcp_toolset.approval_required()]`.

## Package layout

```
src/{{ cookiecutter.package_name }}/
├── cli.py            # Click CLI — one subcommand per stage + `run` for full pipeline
├── config.py         # Settings (pydantic-settings), Vertex AI config, get_model(), get_flash_model()
├── pipeline.py       # run_with_retries(), run_agent()
├── capabilities.py   # ToolLogging + default_capabilities (context management always enabled)
├── agents/           # One file per agent, plus that agent's private deps/models/tools by default
├── models/           # Shared pipeline inputs and cross-agent domain models
├── toolsets/         # browsing.py (base), shared toolsets, mcp.py (FilteredMCPServerStdio)
└── stages/           # One file per stage, plain async functions
```

## Commands

```bash
uv run {{ cookiecutter.cli_name }} --help       # CLI help
uv run {{ cookiecutter.cli_name }} run ...       # Full pipeline
make check                                       # lint + typecheck + test
uv run basedpyright                              # Type checking
uv run ruff check . && uv run ruff format .      # Lint and format
uv run pytest                                    # Unit tests
uv run pytest -m integration                     # Integration tests (require API key)
```
