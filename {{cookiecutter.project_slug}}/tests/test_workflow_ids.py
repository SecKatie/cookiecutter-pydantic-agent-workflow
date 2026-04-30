from __future__ import annotations

from {{ cookiecutter.package_name }}.workflow_ids import (
    agent_workflow_id,
    run_key,
    stage_workflow_id,
)


def test_run_key_is_deterministic() -> None:
    first = run_key(
        "Example:1.0",
        options={"upload": True},
        freshness={"comment": "abc"},
    )
    second = run_key(
        "Example:1.0",
        options={"upload": True},
        freshness={"comment": "abc"},
    )

    assert first == second
    assert first.startswith("{{ cookiecutter.cli_name }}:Example:1.0:")


def test_run_key_changes_when_inputs_change() -> None:
    base = run_key("Example:1.0", options={"upload": True})
    changed = run_key("Example:1.0", options={"upload": False})

    assert base != changed


def test_stage_and_agent_workflow_ids() -> None:
    run_id = run_key("Example:1.0")

    assert stage_workflow_id(run_id, "analysis") == f"{run_id}:stage:analysis"
    assert (
        agent_workflow_id(run_id, "example-discovery", label="retry")
        == f"{run_id}:agent:example-discovery:retry"
    )
