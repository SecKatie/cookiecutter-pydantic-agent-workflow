from __future__ import annotations

from {{ cookiecutter.package_name }}.dbos_runtime import default_workflow_id
from {{ cookiecutter.package_name }}.models.inputs import PipelineInput


def test_default_workflow_id_is_deterministic() -> None:
    pipeline_input = PipelineInput(product="Example", version="1.0")
    first = default_workflow_id(pipeline_input)
    second = default_workflow_id(PipelineInput(product="Example", version="1.0"))

    assert first == second
    assert first.startswith("{{ cookiecutter.cli_name }}:Example:1.0:")


def test_default_workflow_id_changes_when_inputs_change() -> None:
    base = default_workflow_id(PipelineInput(product="Example", version="1.0"))
    changed = default_workflow_id(PipelineInput(product="Example", version="2.0"))

    assert base != changed
