from __future__ import annotations

import asyncio
import sys

import click
from dbos import SetWorkflowID
from rich.console import Console

from .dbos_runtime import launch_dbos
from .models.example_workflow import ExampleWorkflowResult
from .models.inputs import PipelineInput
from .workflows import (
    DurableRunRequest,
    durable_run_id,
    run_example_workflow,
)

console = Console()


@click.group()
def cli() -> None:
    """{{ cookiecutter.project_name }} CLI."""


def _render_example_summary(result: ExampleWorkflowResult) -> None:
    console.print(
        "[bold green]Example workflow complete.[/bold green] "
        f"{len(result.discovery_notes)} discovery notes, "
        f"{len(result.plan_items)} plan items."
    )
    for item in sorted(result.plan_items.values(), key=lambda plan_item: plan_item.id):
        console.print(f"[dim]- [{item.priority}] {item.id}: {item.title}[/dim]")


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
    pipeline_input = PipelineInput(
        product=product,
        version=version,
        workspace_dir=workspace_dir,
    )
    request = DurableRunRequest(pipeline_input=pipeline_input)
    try:
        launch_dbos()
        with SetWorkflowID(durable_run_id(request)):
            durable_result = asyncio.run(run_example_workflow(request))
    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {e}")
        sys.exit(1)
    console.print(f"[dim]Durable run: {durable_result.run_id}[/dim]")
    _render_example_summary(durable_result.result)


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

    async def _pipeline() -> None:
        pipeline_input = PipelineInput(
            product=product,
            version=version,
            workspace_dir=workspace_dir,
        )
        request = DurableRunRequest(pipeline_input=pipeline_input)
        launch_dbos()
        with SetWorkflowID(durable_run_id(request)):
            durable_result = await run_example_workflow(request)
        result = durable_result.result
        run_id = durable_result.run_id
        console.print(
            f"[dim]Example workflow: {len(result.discovery_notes)} discovery notes, "
            f"{len(result.plan_items)} plan items ({run_id})[/dim]"
        )

    try:
        asyncio.run(_pipeline())
    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {e}")
        sys.exit(1)
    console.print("[bold green]Pipeline complete.[/bold green]")
