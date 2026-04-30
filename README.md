# cookiecutter-pydantic-agent-workflow

Cookiecutter template for a Pydantic AI multi-agent workflow with a CLI, tests,
workspace-aware toolsets, and MCP integration scaffolding.

## What It Generates

- A Python 3.11 project managed with `uv`
- An example discovery and planning multi-agent workflow
- Shared browsing and repository toolsets scoped to a workspace root
- DBOS durable execution with local SQLite enabled by default
- An Agent2Agent endpoint for remotely calling the full durable workflow or individual phases
- Local Logfire/OpenTelemetry tracing with optional OTLP export
- Pydantic Evals starter dataset for output and span-shape regression checks
- Stable workflow IDs, atomic YAML artifact helpers, and tool side-effect profiles
- Generated `AGENTS.md` and `CLAUDE.md` guidance for extending the scaffold correctly
- A Click CLI, pytest suite, Ruff, and basedpyright configuration
- MCP server wrappers with tool filtering for read-only and approval-gated use

## Usage

```bash
uvx cookiecutter .
cd <generated-project>
uv sync
uv run <generated-cli-name> --help
```

## Template Validation

Render the template into a temporary directory, then run checks inside the
rendered project:

```bash
uvx cookiecutter . --no-input --output-dir /tmp/cookiecutter-output
cd /tmp/cookiecutter-output/my-agent-pipeline
uv run pytest
uv run ruff check .
```

## License

Apache-2.0. Generated projects also include an Apache-2.0 `LICENSE` file and
package metadata by default.
