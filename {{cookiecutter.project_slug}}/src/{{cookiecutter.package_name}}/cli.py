from __future__ import annotations

import asyncio
import sys

import click
from dbos import DBOS
from rich.console import Console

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
