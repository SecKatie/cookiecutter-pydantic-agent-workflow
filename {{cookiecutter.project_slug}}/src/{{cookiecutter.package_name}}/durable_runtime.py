"""DBOS durable runtime configuration and agent execution."""

from __future__ import annotations

from typing import Any, ClassVar, TypeVar

from dbos import DBOS, DBOSConfig, SetWorkflowID
from pydantic import BaseModel, ConfigDict, Field
from pydantic_ai import Agent
from pydantic_ai.durable_exec.dbos import DBOSAgent

from .config import Settings, get_settings
from .models.example_workflow import ExampleWorkflowResult
from .models.inputs import PipelineInput
from .telemetry import (
    TelemetryCorrelation,
    configure_telemetry,
    reset_telemetry_for_tests,
    telemetry_span,
)
from .workflow_ids import run_key

DBOS_APPLICATION_NAME = "{{ cookiecutter.project_slug }}"
TDeps = TypeVar("TDeps")
TOutput = TypeVar("TOutput")

_configured = False
_launched = False
_agent_wrappers: dict[str, DBOSAgent[Any, Any]] = {}


def dbos_database_url(settings: Settings | None = None) -> str:
    dbos_path = (settings or get_settings()).effective_dbos_database_path.expanduser()
    return f"sqlite:///{dbos_path}"


def dbos_config(settings: Settings | None = None) -> DBOSConfig:
    current = settings or get_settings()
    return {
        "name": DBOS_APPLICATION_NAME,
        "system_database_url": dbos_database_url(current),
        "run_admin_server": current.dbos_run_admin_server,
    }


def configure_dbos(settings: Settings | None = None) -> None:
    global _configured

    if _configured:
        return
    current = settings or get_settings()
    configure_telemetry(current)
    current.effective_dbos_database_path.expanduser().parent.mkdir(
        parents=True,
        exist_ok=True,
    )
    DBOS(config=dbos_config(current))
    register_pipeline_agents()
    _configured = True


def launch_dbos(settings: Settings | None = None) -> None:
    global _launched

    configure_dbos(settings)
    if not _launched:
        DBOS.launch()
        _launched = True


def reset_dbos_for_tests() -> None:
    global _configured, _launched

    if _configured:
        DBOS.destroy(destroy_registry=False, workflow_completion_timeout_sec=0)
    _configured = False
    _launched = False
    _agent_wrappers.clear()
    reset_telemetry_for_tests()


def get_dbos_agent(agent: Agent[Any, Any]) -> DBOSAgent[Any, Any]:
    name = agent.name
    if not name:
        raise ValueError("Durable agents must have a stable non-empty name.")
    wrapper = _agent_wrappers.get(name)
    if wrapper is None:
        wrapper = DBOSAgent(
            agent,
            model_step_config={"retries_allowed": True, "max_attempts": 3},
            mcp_step_config={"retries_allowed": True, "max_attempts": 3},
            parallel_execution_mode="parallel_ordered_events",
        )
        _agent_wrappers[name] = wrapper
    return wrapper


def register_pipeline_agents() -> None:
    """Register all generated pipeline agents before DBOS launches."""
    from .agents.discovery_agent import discovery_agent
    from .agents.planning_agent import planning_agent

    for agent in (discovery_agent, planning_agent):
        get_dbos_agent(agent)


async def run_dbos_agent(
    agent: Agent[TDeps, TOutput],
    deps: TDeps,
    prompt: str,
    *,
    usage_limits: Any = None,
    workflow_id: str,
) -> TOutput:
    dbos_agent = get_dbos_agent(agent)
    agent_name = agent.name
    if not agent_name:
        raise ValueError("Durable agents must have a stable non-empty name.")
    run_id = workflow_id.partition(":agent:")[0]
    with SetWorkflowID(workflow_id), telemetry_span(
        f"{agent_name}.run",
        span_name=f"{agent_name}.run",
        correlation=TelemetryCorrelation(
            run_id=run_id,
            agent_name=agent_name,
            dbos_workflow_id=workflow_id,
        ),
        agent_name=agent_name,
    ):
        result = await dbos_agent.run(prompt, deps=deps, usage_limits=usage_limits)
    return result.output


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
