"""Serializable DBOS workflow entry points for the generated pipeline."""

from __future__ import annotations

import hashlib
import json
from typing import Any, ClassVar

from dbos import DBOS
from pydantic import BaseModel, ConfigDict, Field

from .models.example_workflow import ExampleWorkflowResult
from .models.inputs import PipelineInput
from .telemetry import TelemetryCorrelation, telemetry_span

STATE_SCHEMA_VERSION = "{{ cookiecutter.project_slug }}-workflow-v1"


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


def _run_key(
    subject: str,
    *,
    options: dict[str, Any] | None = None,
    freshness: dict[str, Any] | None = None,
) -> str:
    payload = {
        "subject": subject,
        "options": options or {},
        "freshness": freshness or {},
        "state_schema_version": STATE_SCHEMA_VERSION,
    }
    encoded = json.dumps(payload, sort_keys=True, default=str).encode()
    digest = hashlib.sha256(encoded).hexdigest()
    return f"{{ cookiecutter.cli_name }}:{subject}:{digest[:24]}"


def durable_run_id(request: DurableRunRequest) -> str:
    subject = f"{request.pipeline_input.product}:{request.pipeline_input.version}"
    return _run_key(subject, options=request.options, freshness=request.freshness)


@DBOS.workflow(name="{{ cookiecutter.cli_name }}-run-example")
async def run_example_workflow(request: DurableRunRequest) -> DurableRunResult:
    from .stages.example import run_example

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
