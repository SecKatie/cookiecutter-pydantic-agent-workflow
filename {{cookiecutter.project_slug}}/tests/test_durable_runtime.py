from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any, cast

import pytest


def test_settings_keep_dbos_admin_server_off_by_default() -> None:
    from {{ cookiecutter.package_name }}.config import Settings

    assert Settings().dbos_run_admin_server is False


def test_durable_agent_requires_stable_name(monkeypatch: pytest.MonkeyPatch) -> None:
    from {{ cookiecutter.package_name }} import dbos_runtime

    @dataclass
    class FakeDBOSAgentBase:
        agent: object
        model_step_config: dict[str, object] | None = None
        mcp_step_config: dict[str, object] | None = None
        parallel_execution_mode: str | None = None

        def __init__(self, agent: object, **kwargs: Any) -> None:
            self.agent = agent
            self.model_step_config = kwargs.get("model_step_config")
            self.mcp_step_config = kwargs.get("mcp_step_config")
            self.parallel_execution_mode = kwargs.get("parallel_execution_mode")

    monkeypatch.setattr(dbos_runtime, "DBOSAgent", FakeDBOSAgentBase)

    nameless = SimpleNamespace(name="")
    with pytest.raises(ValueError, match="stable non-empty name"):
        dbos_runtime.DurableAgent(cast(Any, nameless))
