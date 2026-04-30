"""Durable wrappers around the editable example workflow."""

from __future__ import annotations

import asyncio

from dbos import DBOS

from .dbos_runtime import default_workflow_id, run_workflow
from .example_models import ExampleWorkflowResult
from .example_workflow import build_pipeline_input, run_custom_workflow
from .models.inputs import PipelineInput
from .telemetry import TelemetryCorrelation, telemetry_span


@DBOS.step(name="{{ cookiecutter.cli_name }}-run-custom-workflow")
async def run_custom_workflow_step(
    pipeline_input: PipelineInput,
    run_id: str,
) -> ExampleWorkflowResult:
    return await run_custom_workflow(pipeline_input, run_id)


@DBOS.workflow(name="{{ cookiecutter.cli_name }}-run-example")
async def run_example_workflow(pipeline_input: PipelineInput) -> ExampleWorkflowResult:
    run_id = default_workflow_id(pipeline_input)
    with telemetry_span(
        "{{ cookiecutter.cli_name }} workflow {stage}",
        span_name="{{ cookiecutter.cli_name }}.workflow.run",
        correlation=TelemetryCorrelation(
            run_id=run_id,
            stage="run",
            dbos_workflow_id=run_id,
        ),
        stage="run",
    ):
        return await run_custom_workflow_step(pipeline_input, run_id)


async def run_example_pipeline(
    product: str,
    version: str,
    *,
    workspace_dir: str = ".",
) -> tuple[str, ExampleWorkflowResult]:
    pipeline_input = build_pipeline_input(
        product,
        version,
        workspace_dir=workspace_dir,
    )
    return await run_workflow(
        run_example_workflow,
        pipeline_input,
    )


def run_example_pipeline_sync(
    product: str,
    version: str,
    *,
    workspace_dir: str = ".",
) -> tuple[str, ExampleWorkflowResult]:
    return asyncio.run(
        run_example_pipeline(
            product,
            version,
            workspace_dir=workspace_dir,
        )
    )


__all__ = [
    "run_custom_workflow_step",
    "run_example_pipeline",
    "run_example_pipeline_sync",
    "run_example_workflow",
]
