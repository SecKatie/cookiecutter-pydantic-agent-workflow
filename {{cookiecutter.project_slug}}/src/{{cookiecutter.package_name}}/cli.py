from __future__ import annotations

import sys

import click
from rich.console import Console

from .workflows import run_example_pipeline_sync

console = Console()


@click.group()
def cli() -> None:
    """{{ cookiecutter.project_name }} CLI."""


def _render_example_summary(result) -> None:
    console.print(
        f"[bold green]Example workflow complete.[/bold green] {result.summary()}"
    )
    for item_summary in result.plan_item_summaries():
        console.print(f"[dim]- {item_summary}[/dim]")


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
    try:
        run_id, result = run_example_pipeline_sync(
            product,
            version,
            workspace_dir=workspace_dir,
        )
    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {e}")
        sys.exit(1)
    console.print(f"[dim]Durable run: {run_id}[/dim]")
    _render_example_summary(result)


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

    try:
        run_id, result = run_example_pipeline_sync(
            product,
            version,
            workspace_dir=workspace_dir,
        )
        console.print(
            f"[dim]Example workflow: {result.summary()} ({run_id})[/dim]"
        )
    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {e}")
        sys.exit(1)
    console.print("[bold green]Pipeline complete.[/bold green]")
