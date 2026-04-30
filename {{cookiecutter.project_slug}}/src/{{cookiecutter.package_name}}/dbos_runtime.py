"""DBOS durable runtime configuration and agent execution.

Public API:
    DurableAgent: wrap a `pydantic_ai.Agent` with project-default DBOSAgent config.
    default_agent_usage_limits: default per-agent usage budget.
"""

from __future__ import annotations

from typing import Any, Generic, TypeVar

from dbos import DBOS, DBOSConfig
from pydantic_ai import Agent
from pydantic_ai.durable_exec.dbos import DBOSAgent
from pydantic_ai.usage import UsageLimits

from .config import Settings, get_settings
from .telemetry import configure_telemetry

__all__ = [
    "DurableAgent",
    "default_agent_usage_limits",
]

_DBOS_APPLICATION_NAME = "{{ cookiecutter.project_slug }}"
_DEFAULT_AGENT_REQUEST_LIMIT = 250

TDeps = TypeVar("TDeps")
TOutput = TypeVar("TOutput")


class DurableAgent(DBOSAgent[TDeps, TOutput], Generic[TDeps, TOutput]):
    """DBOSAgent preconfigured with project defaults for durable execution.

    Construction registers the agent's `run` as a `@DBOS.workflow`. Invocation
    via `run(...)` applies the project-default `UsageLimits` if the caller did
    not pass one. Call `DBOS.launch()` once in the runtime entry point before
    invoking decorated workflows.
    """

    def __init__(self, agent: Agent[TDeps, TOutput]) -> None:
        if not agent.name:
            raise ValueError("Durable agents must have a stable non-empty name.")
        super().__init__(
            agent,
            model_step_config={"retries_allowed": True, "max_attempts": 3},
            mcp_step_config={"retries_allowed": True, "max_attempts": 3},
            parallel_execution_mode="parallel_ordered_events",
        )

    async def run(self, *args: Any, **kwargs: Any) -> Any:
        kwargs.setdefault("usage_limits", default_agent_usage_limits())
        return await super().run(*args, **kwargs)


def default_agent_usage_limits() -> UsageLimits:
    """Default per-agent usage budget for generated workflows."""
    return UsageLimits(request_limit=_DEFAULT_AGENT_REQUEST_LIMIT)


# --- Internals --------------------------------------------------------------


_configured = False


def _dbos_database_url(settings: Settings) -> str:
    return f"sqlite:///{settings.effective_dbos_database_path.expanduser()}"


def _dbos_config(settings: Settings) -> DBOSConfig:
    return {
        "name": _DBOS_APPLICATION_NAME,
        "system_database_url": _dbos_database_url(settings),
        "run_admin_server": settings.dbos_run_admin_server,
    }


def _configure_dbos() -> None:
    """Configure DBOS and telemetry. Idempotent. Runs at module load."""
    global _configured
    if _configured:
        return
    settings = get_settings()
    configure_telemetry(settings)
    settings.effective_dbos_database_path.expanduser().parent.mkdir(
        parents=True,
        exist_ok=True,
    )
    DBOS(config=_dbos_config(settings))
    _configured = True


# Configure DBOS at module load so `DurableAgent` wrapping works in agent modules.
_configure_dbos()
