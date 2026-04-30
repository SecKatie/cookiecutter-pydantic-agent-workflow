from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest

from {{ cookiecutter.package_name }}.config import Settings
from {{ cookiecutter.package_name }}.durable_runtime import (
    DBOSRuntime,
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
    from {{ cookiecutter.package_name }} import durable_runtime

    monkeypatch.setattr(durable_runtime, "DBOSAgent", FakeDBOSAgent)
    runtime = DBOSRuntime()
    agent = SimpleNamespace(name="example-agent")

    first = runtime.get_agent(cast(Any, agent))
    second = runtime.get_agent(cast(Any, agent))

    assert first is second
    assert isinstance(first, FakeDBOSAgent)
    assert first.model_step_config == {"retries_allowed": True, "max_attempts": 3}


def test_runtime_requires_stable_agent_name() -> None:
    runtime = DBOSRuntime()
    agent = SimpleNamespace(name="")

    with pytest.raises(ValueError, match="stable non-empty name"):
        runtime.get_agent(cast(Any, agent))


def test_run_queue_requires_serial_sqlite_concurrency(tmp_path: Path) -> None:
    runtime = DBOSRuntime()
    settings = Settings(
        app_dir=tmp_path,
        dbos_database_path=tmp_path / "dbos.sqlite",
        dbos_queue_concurrency=2,
    )

    with pytest.raises(ValueError, match="concurrency must remain 1"):
        runtime.run_queue(settings)
