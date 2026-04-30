from __future__ import annotations

from {{ cookiecutter.package_name }}.models.inputs import PipelineInput
from {{ cookiecutter.package_name }}.workflows import DurableRunRequest, durable_run_id


def test_durable_run_id_is_deterministic() -> None:
    first = durable_run_id(
        DurableRunRequest(
            pipeline_input=PipelineInput(product="Example", version="1.0"),
            options={"upload": True},
            freshness={"comment": "abc"},
        )
    )
    second = durable_run_id(
        DurableRunRequest(
            pipeline_input=PipelineInput(product="Example", version="1.0"),
            options={"upload": True},
            freshness={"comment": "abc"},
        )
    )

    assert first == second
    assert first.startswith("{{ cookiecutter.cli_name }}:Example:1.0:")


def test_durable_run_id_changes_when_inputs_change() -> None:
    base = durable_run_id(
        DurableRunRequest(
            pipeline_input=PipelineInput(product="Example", version="1.0"),
            options={"upload": True},
        )
    )
    changed = durable_run_id(
        DurableRunRequest(
            pipeline_input=PipelineInput(product="Example", version="1.0"),
            options={"upload": False},
        )
    )

    assert base != changed
