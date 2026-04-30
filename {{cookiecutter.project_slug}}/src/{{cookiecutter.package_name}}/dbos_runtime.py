"""DBOS durable runtime configuration and agent execution."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Awaitable, Callable
from typing import Any, TypeVar

from dbos import DBOS, DBOSConfig, SetWorkflowID
from pydantic import BaseModel
from pydantic_ai import Agent
from pydantic_ai.durable_exec.dbos import DBOSAgent

from .config import Settings, get_settings
from .telemetry import (
    TelemetryCorrelation,
    configure_telemetry,
    dbos_telemetry_span,
    reset_telemetry_for_tests,
)

DBOS_APPLICATION_NAME = "{{ cookiecutter.project_slug }}"
WORKFLOW_STATE_SCHEMA_VERSION = "{{ cookiecutter.project_slug }}-workflow-v1"
TDeps = TypeVar("TDeps")
TOutput = TypeVar("TOutput")
TWorkflowInput = TypeVar("TWorkflowInput", bound=BaseModel)
TResult = TypeVar("TResult")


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


def make_workflow_id(
    prefix: str,
    subject: str,
    payload: BaseModel | dict[str, object] | None = None,
    *,
    schema_version: str,
) -> str:
    if isinstance(payload, BaseModel):
        serialized_payload: object = payload.model_dump(mode="json")
    else:
        serialized_payload = payload or {}
    encoded = json.dumps(
        {
            "subject": subject,
            "payload": serialized_payload,
            "state_schema_version": schema_version,
        },
        sort_keys=True,
        default=str,
    ).encode()
    digest = hashlib.sha256(encoded).hexdigest()
    return f"{prefix}:{subject}:{digest[:24]}"


def workflow_subject(workflow_input: object) -> str:
    """Return the default human-readable subject for a workflow input."""
    product = getattr(workflow_input, "product", None)
    version = getattr(workflow_input, "version", None)
    if product and version:
        return f"{product}:{version}"
    return workflow_input.__class__.__name__


def default_workflow_id(
    workflow_input: BaseModel | dict[str, object],
    *,
    prefix: str = "{{ cookiecutter.cli_name }}",
    subject: str | None = None,
    schema_version: str = WORKFLOW_STATE_SCHEMA_VERSION,
) -> str:
    """Build the durable workflow id used by generated pipeline entry points."""
    return make_workflow_id(
        prefix,
        subject or workflow_subject(workflow_input),
        workflow_input,
        schema_version=schema_version,
    )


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


def _stable_agent_name(agent: Agent[Any, Any]) -> str:
    name = agent.name
    if not name:
        raise ValueError("Durable agents must have a stable non-empty name.")
    return name


def _agent_workflow_id(run_id: str, agent_name: str, *, label: str = "") -> str:
    label_suffix = f":{label}" if label else ""
    return f"{run_id}:agent:{agent_name}{label_suffix}"


def get_dbos_agent(agent: Agent[Any, Any]) -> DBOSAgent[Any, Any]:
    name = _stable_agent_name(agent)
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
    from .example_discover_agent import discovery_agent
    from .example_planner_agent import planning_agent

    for agent in (discovery_agent, planning_agent):
        get_dbos_agent(agent)


async def run_agent(
    agent: Agent[TDeps, TOutput],
    deps: TDeps,
    prompt: str,
    *,
    run_id: str,
    usage_limits: Any = None,
    label: str = "",
) -> TOutput:
    dbos_agent = get_dbos_agent(agent)
    agent_name = _stable_agent_name(agent)
    workflow_id = _agent_workflow_id(run_id, agent_name, label=label)
    with dbos_telemetry_span(
        workflow_id,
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


async def run_workflow(
    workflow: Callable[[TWorkflowInput], Awaitable[TResult]],
    workflow_input: TWorkflowInput,
) -> tuple[str, TResult]:
    """Launch DBOS and run a decorated workflow with a deterministic id."""
    workflow_id = default_workflow_id(workflow_input)
    launch_dbos()
    with SetWorkflowID(workflow_id):
        return workflow_id, await workflow(workflow_input)
