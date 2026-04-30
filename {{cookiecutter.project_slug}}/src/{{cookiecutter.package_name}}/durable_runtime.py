"""DBOS durable runtime configuration and agent execution."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, TypeVar

from dbos import DBOS, DBOSConfig, Queue, SetWorkflowID
from pydantic_ai import Agent
from pydantic_ai.durable_exec.dbos import DBOSAgent

from .config import Settings, get_settings
from .telemetry import (
    TelemetryCorrelation,
    configure_telemetry,
    reset_telemetry_for_tests,
)

DBOS_APPLICATION_NAME = "{{ cookiecutter.project_slug }}"
TDeps = TypeVar("TDeps")
TOutput = TypeVar("TOutput")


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


@dataclass
class DBOSRuntime:
    configured: bool = False
    launched: bool = False
    queue: Queue | None = None
    agent_wrappers: dict[str, DBOSAgent[Any, Any]] = field(default_factory=dict)

    def configure(self, settings: Settings | None = None) -> None:
        if self.configured:
            return
        current = settings or get_settings()
        configure_telemetry(current)
        current.effective_dbos_database_path.expanduser().parent.mkdir(
            parents=True,
            exist_ok=True,
        )
        DBOS(config=dbos_config(current))
        register_pipeline_agents()
        self.configured = True

    def launch(self, settings: Settings | None = None) -> None:
        self.configure(settings)
        if not self.launched:
            DBOS.launch()
            self.launched = True

    def reset_for_tests(self) -> None:
        if self.configured:
            DBOS.destroy(destroy_registry=False, workflow_completion_timeout_sec=0)
        self.configured = False
        self.launched = False
        self.queue = None
        self.agent_wrappers.clear()
        reset_telemetry_for_tests()

    def run_queue(self, settings: Settings | None = None) -> Queue:
        concurrency = (settings or get_settings()).dbos_queue_concurrency
        if concurrency != 1:
            raise ValueError("DBOS queue concurrency must remain 1 for local SQLite durable mode.")
        if self.queue is None:
            self.queue = Queue("{{ cookiecutter.cli_name }}-runs", concurrency=1)
        return self.queue

    def get_agent(self, agent: Agent[Any, Any]) -> DBOSAgent[Any, Any]:
        name = agent.name
        if not name:
            raise ValueError("Durable agents must have a stable non-empty name.")
        wrapper = self.agent_wrappers.get(name)
        if wrapper is None:
            wrapper = DBOSAgent(
                agent,
                model_step_config={"retries_allowed": True, "max_attempts": 3},
                mcp_step_config={"retries_allowed": True, "max_attempts": 3},
                parallel_execution_mode="parallel_ordered_events",
            )
            self.agent_wrappers[name] = wrapper
        return wrapper


_runtime = DBOSRuntime()


def configure_dbos(settings: Settings | None = None) -> None:
    _runtime.configure(settings)


def launch_dbos(settings: Settings | None = None) -> None:
    _runtime.launch(settings)


def reset_dbos_for_tests() -> None:
    _runtime.reset_for_tests()


def run_queue(settings: Settings | None = None) -> Queue:
    return _runtime.run_queue(settings)


def get_dbos_agent(agent: Agent[Any, Any]) -> DBOSAgent[Any, Any]:
    return _runtime.get_agent(agent)


def register_pipeline_agents() -> None:
    """Register all generated pipeline agents before DBOS launches."""
    from .agents.discovery_agent import discovery_agent
    from .agents.planning_agent import planning_agent

    for agent in (discovery_agent, planning_agent):
        get_dbos_agent(agent)


async def run_dbos_agent(
    agent: Agent[TDeps, TOutput],
    deps_factory: Callable[[], TDeps],
    prompt: str,
    *,
    usage_limits: Any = None,
    workflow_id: str,
) -> TOutput:
    deps = deps_factory()
    dbos_agent = get_dbos_agent(agent)
    launch_dbos()
    agent_name = agent.name or "agent"
    run_id = workflow_id.split(":agent:", maxsplit=1)[0]
    with SetWorkflowID(workflow_id):
        from .telemetry import telemetry_span

        with telemetry_span(
            "{agent_name}.run",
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
