from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest
from pydantic import BaseModel

from {{ cookiecutter.package_name }}.config import Settings
from {{ cookiecutter.package_name }}.dbos_runtime import (
    dbos_config,
    dbos_database_url,
)


@dataclass
class FakeDBOSAgent:
    agent: object
    model_step_config: dict[str, object] | None = None
    mcp_step_config: dict[str, object] | None = None
    parallel_execution_mode: str | None = None


def test_dbos_database_url_uses_local_sqlite_path(tmp_path: Path) -> None:
    settings = Settings(app_dir=tmp_path, dbos_database_path=tmp_path / "dbos.sqlite")

    assert dbos_database_url(settings) == f"sqlite:///{tmp_path / 'dbos.sqlite'}"
    assert dbos_config(settings).get("run_admin_server") is True


def test_runtime_wraps_agents_by_stable_name(monkeypatch: pytest.MonkeyPatch) -> None:
    from {{ cookiecutter.package_name }} import dbos_runtime

    monkeypatch.setattr(dbos_runtime, "DBOSAgent", FakeDBOSAgent)
    dbos_runtime.reset_dbos_for_tests()
    agent = SimpleNamespace(name="example-agent")

    first = dbos_runtime.get_dbos_agent(cast(Any, agent))
    second = dbos_runtime.get_dbos_agent(cast(Any, agent))

    assert first is second
    assert isinstance(first, FakeDBOSAgent)
    assert first.model_step_config == {"retries_allowed": True, "max_attempts": 3}


def test_runtime_requires_stable_agent_name() -> None:
    from {{ cookiecutter.package_name }} import dbos_runtime

    agent = SimpleNamespace(name="")

    with pytest.raises(ValueError, match="stable non-empty name"):
        dbos_runtime.get_dbos_agent(cast(Any, agent))


async def test_run_agent_derives_workflow_id_from_run_and_agent_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from {{ cookiecutter.package_name }} import dbos_runtime

    captured: dict[str, str] = {}

    class FakeRunner:
        async def run(self, prompt: str, **kwargs: object) -> SimpleNamespace:
            assert prompt == "prompt"
            assert kwargs["deps"] == "deps"
            return SimpleNamespace(output="done")

    @contextmanager
    def fake_span(workflow_id: str, *args: object, **kwargs: object):
        captured["workflow_id"] = workflow_id
        yield

    monkeypatch.setattr(dbos_runtime, "get_dbos_agent", lambda agent: FakeRunner())
    monkeypatch.setattr(dbos_runtime, "dbos_telemetry_span", fake_span)
    agent = SimpleNamespace(name="example-discovery")

    output = await dbos_runtime.run_agent(
        cast(Any, agent),
        "deps",
        "prompt",
        run_id="run-123",
        label="retry",
    )

    assert output == "done"
    assert captured["workflow_id"] == "run-123:agent:example-discovery:retry"


async def test_run_workflow_launches_dbos_and_assigns_request_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from {{ cookiecutter.package_name }} import dbos_runtime

    calls: list[str] = []

    @contextmanager
    def fake_workflow_id(workflow_id: str):
        calls.append(f"workflow:{workflow_id}")
        yield

    class Request(BaseModel):
        name: str = "example"

    async def workflow(request: Request) -> str:
        calls.append(f"request:{request.name}")
        return "done"

    monkeypatch.setattr(dbos_runtime, "launch_dbos", lambda: calls.append("launch"))
    monkeypatch.setattr(dbos_runtime, "SetWorkflowID", fake_workflow_id)

    run_id, result = await dbos_runtime.run_workflow(
        workflow,
        Request(),
    )

    assert result == "done"
    assert run_id.startswith("{{ cookiecutter.cli_name }}:Request:")
    assert calls == ["launch", f"workflow:{run_id}", "request:example"]
