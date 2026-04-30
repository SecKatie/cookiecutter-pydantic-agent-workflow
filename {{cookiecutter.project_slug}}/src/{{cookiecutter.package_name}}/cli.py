from __future__ import annotations

import asyncio
import os
import sys

import click
from dbos import DBOS
from rich.console import Console

from .evals.example_workflow import run_example_eval
from .example_workflow import ExampleWorkflowResult, example_workflow
from .models.inputs import PipelineInput

console = Console()

DBOS.launch()


@click.group()
def cli() -> None:
    """{{ cookiecutter.project_name }} CLI."""


def _render_example_summary(result: ExampleWorkflowResult) -> None:
    console.print(
        f"[bold green]Example workflow complete.[/bold green] {result.summary()}"
    )
    for item_summary in result.plan_item_summaries():
        console.print(f"[dim]- {item_summary}[/dim]")


async def _run_example(product: str, version: str, workspace_dir: str) -> None:
    try:
        pipeline_input = PipelineInput(
            product=product,
            version=version,
            workspace_dir=workspace_dir,
        )
        result = await example_workflow(pipeline_input)
    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {e}")
        sys.exit(1)
    _render_example_summary(result)


async def _run_pipeline(product: str, version: str, workspace_dir: str) -> None:
    try:
        pipeline_input = PipelineInput(
            product=product,
            version=version,
            workspace_dir=workspace_dir,
        )
        result = await example_workflow(pipeline_input)
        console.print(f"[dim]Example workflow: {result.summary()}[/dim]")
    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {e}")
        sys.exit(1)
    console.print("[bold green]Pipeline complete.[/bold green]")


async def _run_evals() -> None:
    try:
        report = await run_example_eval(progress=False)
    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {e}")
        sys.exit(1)
    report.print(console=console, include_metadata=True)


@cli.command()
@click.option("--product", required=True, help="Product name to analyze")
@click.option("--version", required=True, help="Product version")
@click.option(
    "--workspace-dir",
    default=".",
    show_default=True,
    help="Workspace root for local browsing and repository tools",
)
def example(product: str, version: str, workspace_dir: str) -> None:
    """Run the example multi-agent workflow."""
    asyncio.run(_run_example(product, version, workspace_dir))


@cli.command()
@click.option("--product", required=True, help="Product name to analyze")
@click.option("--version", required=True, help="Product version")
@click.option(
    "--workspace-dir",
    default=".",
    show_default=True,
    help="Workspace root for local browsing and repository tools",
)
def run(product: str, version: str, workspace_dir: str) -> None:
    """Run the full pipeline."""
    asyncio.run(_run_pipeline(product, version, workspace_dir))


@cli.command("serve-a2a")
@click.option("--host", default="127.0.0.1", show_default=True, help="Host to bind")
@click.option("--port", default=8000, show_default=True, help="Port to bind")
@click.option(
    "--public-url",
    default=None,
    help="URL advertised in the A2A agent card; defaults from host and port",
)
@click.option("--reload", is_flag=True, help="Enable uvicorn reload mode")
def serve_a2a(host: str, port: int, public_url: str | None, reload: bool) -> None:
    """Serve the workflow orchestrator as an Agent2Agent endpoint."""
    import uvicorn

    advertised_host = "127.0.0.1" if host == "0.0.0.0" else host
    os.environ["{{ cookiecutter.package_name | upper }}_A2A_URL"] = (
        public_url or f"http://{advertised_host}:{port}"
    )
    uvicorn.run(
        "{{ cookiecutter.package_name }}.a2a:app",
        host=host,
        port=port,
        reload=reload,
    )


@cli.command()
def evals() -> None:
    """Run the Pydantic Evals suite."""
    asyncio.run(_run_evals())
