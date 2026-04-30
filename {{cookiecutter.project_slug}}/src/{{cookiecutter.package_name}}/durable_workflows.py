"""DBOS workflows for durable example pipeline execution."""

from __future__ import annotations

from typing import ClassVar

from dbos import DBOS, SetEnqueueOptions, SetWorkflowID
from pydantic import BaseModel, ConfigDict, Field

from .durable_runtime import launch_dbos, run_queue
from .models.example_workflow import ExampleWorkflowResult
from .models.inputs import PipelineInput
from .stages.example import run_example
from .telemetry import TelemetryCorrelation, telemetry_span
from .workflow_ids import run_key


class DurableRunRequest(BaseModel):
    """Serializable input for one durable generated-project run."""

    pipeline_input: PipelineInput
    options: dict[str, object] = Field(default_factory=dict)
    freshness: dict[str, object] = Field(default_factory=dict)

    model_config: ClassVar[ConfigDict] = ConfigDict(extra="forbid")


class DurableRunResult(BaseModel):
    """Summary returned by the durable example workflow."""

    run_id: str
    result: ExampleWorkflowResult

    model_config: ClassVar[ConfigDict] = ConfigDict(extra="forbid")


def durable_run_id(request: DurableRunRequest) -> str:
    subject = f"{request.pipeline_input.product}:{request.pipeline_input.version}"
    return run_key(subject, options=request.options, freshness=request.freshness)


@DBOS.workflow(name="{{ cookiecutter.cli_name }}-run-example")
async def run_example_workflow(request: DurableRunRequest) -> DurableRunResult:
    run_id = durable_run_id(request)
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
        result = await run_example(request.pipeline_input, durable_run_id=run_id)
    return DurableRunResult(run_id=run_id, result=result)


async def enqueue_example_workflow(request: DurableRunRequest) -> DurableRunResult:
    run_id = durable_run_id(request)
    launch_dbos()
    with SetEnqueueOptions(deduplication_id=run_id), SetWorkflowID(run_id):
        handle = await run_queue().enqueue_async(run_example_workflow, request)
    return await handle.get_result()
