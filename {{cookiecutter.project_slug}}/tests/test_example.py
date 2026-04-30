from __future__ import annotations

from contextlib import contextmanager
from typing import Any

import pytest
from pydantic import ValidationError

from {{ cookiecutter.package_name }}.example_discover_agent import (
    DiscoveryDeps,
    DiscoveryNote,
    DiscoveryResult,
)
from {{ cookiecutter.package_name }}.example_planner_agent import (
    PlanItem,
    PlanningDeps,
    PlanningResult,
)
from {{ cookiecutter.package_name }}.example_workflow import ExampleWorkflowResult
from {{ cookiecutter.package_name }}.models.inputs import PipelineInput


@pytest.fixture
def pipeline_input() -> PipelineInput:
    return PipelineInput(product="TestProduct", version="1.0")


@pytest.fixture
def discovery_note() -> DiscoveryNote:
    return DiscoveryNote(
        id="scope-auth",
        note="Authentication flows need ownership and rollout sequencing.",
    )


@pytest.fixture
def discovery_deps(pipeline_input: PipelineInput) -> DiscoveryDeps:
    return DiscoveryDeps(pipeline_input=pipeline_input)


@pytest.fixture
def planning_deps(
    pipeline_input: PipelineInput,
    discovery_note: DiscoveryNote,
) -> PlanningDeps:
    return PlanningDeps(
        pipeline_input=pipeline_input,
        discovery_result=DiscoveryResult(notes=[discovery_note]),
    )


def test_discovery_deps_initialization(discovery_deps: DiscoveryDeps) -> None:
    assert discovery_deps.pipeline_input.product == "TestProduct"
    assert discovery_deps.workspace_dir == "."
    assert discovery_deps.result.notes == []


def test_planning_deps_initialization(planning_deps: PlanningDeps) -> None:
    assert [note.id for note in planning_deps.discovery_result.notes] == ["scope-auth"]
    assert planning_deps.result.plan_items == []


def test_discovery_note_model(discovery_note: DiscoveryNote) -> None:
    assert discovery_note.id == "scope-auth"
    assert discovery_note.note == (
        "Authentication flows need ownership and rollout sequencing."
    )


def test_discovery_deps_manage_notes(
    discovery_deps: DiscoveryDeps,
    discovery_note: DiscoveryNote,
) -> None:
    assert discovery_deps.add_note(
        discovery_note.id,
        discovery_note.note,
    ) == discovery_note
    assert discovery_deps.list_notes() == [discovery_note]

    assert discovery_deps.replace_note("scope-auth", "Updated note.").note == (
        "Updated note."
    )
    assert discovery_deps.delete_note("scope-auth") == "Deleted discovery note scope-auth."
    assert discovery_deps.result.notes == []


def test_plan_item_model() -> None:
    item = PlanItem(
        id="plan-auth",
        plan="Ship auth migration plan.",
    )
    assert item.id == "plan-auth"
    assert item.plan == "Ship auth migration plan."


def test_planning_deps_manage_plan_items(planning_deps: PlanningDeps) -> None:
    item = PlanItem(
        id="plan-auth",
        plan="Ship auth migration plan.",
    )

    assert planning_deps.add_plan_item(item.id, item.plan) == item
    assert planning_deps.list_plan_items() == [item]

    assert planning_deps.replace_plan_item("plan-auth", "Updated auth plan.").plan == (
        "Updated auth plan."
    )
    assert planning_deps.delete_plan_item("plan-auth") == "Deleted plan item plan-auth."
    assert planning_deps.result.plan_items == []


def test_example_workflow_result(discovery_note: DiscoveryNote) -> None:
    item = PlanItem(
        id="plan-auth",
        plan="Ship auth migration plan.",
    )
    result = ExampleWorkflowResult(
        discovery_notes={discovery_note.id: discovery_note},
        plan_items={item.id: item},
    )
    assert len(result.discovery_notes) == 1
    assert len(result.plan_items) == 1
    assert result.plan_items["plan-auth"].plan == "Ship auth migration plan."


async def test_example_workflow_emits_phase_spans(
    monkeypatch: pytest.MonkeyPatch,
    pipeline_input: PipelineInput,
    discovery_note: DiscoveryNote,
) -> None:
    from {{ cookiecutter.package_name }} import example_workflow as workflow_module

    item = PlanItem(
        id="plan-auth",
        plan="Ship auth migration plan.",
    )
    span_names: list[str] = []

    @contextmanager
    def fake_logfire_span(
        message_template: str,
        *,
        _span_name: str | None = None,
        **attributes: Any,
    ):
        span_names.append(_span_name or message_template)
        yield

    async def fake_discovery_run(*args: Any, deps: DiscoveryDeps, **kwargs: Any) -> None:
        deps.result.notes.append(discovery_note)

    async def fake_planning_run(*args: Any, deps: PlanningDeps, **kwargs: Any) -> None:
        deps.result.plan_items.append(item)

    async def fake_persist_result(result: ExampleWorkflowResult) -> str:
        with workflow_module.logfire.span(
            "example.persist_result",
        ):
            return "/tmp/result.json"

    monkeypatch.setattr(workflow_module.logfire, "span", fake_logfire_span)
    monkeypatch.setattr(
        workflow_module.durable_discovery_agent,
        "run",
        fake_discovery_run,
    )
    monkeypatch.setattr(
        workflow_module.durable_planning_agent,
        "run",
        fake_planning_run,
    )

    discovery_result = await workflow_module.discover(pipeline_input)
    planning_result = await workflow_module.plan(pipeline_input, discovery_result)
    with workflow_module.logfire.span("example.build_result"):
        result = ExampleWorkflowResult(
            discovery_notes={note.id: note for note in discovery_result.notes},
            plan_items={
                plan_item.id: plan_item
                for plan_item in planning_result.plan_items
            },
        )
    await fake_persist_result(result)

    assert result.discovery_notes == {discovery_note.id: discovery_note}
    assert result.plan_items == {item.id: item}
    assert span_names == [
        "example.discover",
        "example.plan",
        "example.build_result",
        "example.persist_result",
    ]


def test_agent_output_models(discovery_note: DiscoveryNote) -> None:
    item = PlanItem(
        id="plan-auth",
        plan="Ship auth migration plan.",
    )

    assert DiscoveryResult(notes=[discovery_note]).notes[0].id == "scope-auth"
    assert PlanningResult(plan_items=[item]).plan_items[0].id == "plan-auth"


def test_discovery_output_requires_unique_note_ids(discovery_note: DiscoveryNote) -> None:
    duplicate = discovery_note.model_copy()

    with pytest.raises(ValidationError, match="Discovery note ids must be unique"):
        DiscoveryResult(notes=[discovery_note, duplicate])


def test_planning_output_requires_unique_plan_ids() -> None:
    item = PlanItem(
        id="plan-auth",
        plan="Ship auth migration plan.",
    )
    duplicate = item.model_copy()

    with pytest.raises(ValidationError, match="Plan item ids must be unique"):
        PlanningResult(plan_items=[item, duplicate])


def test_pipeline_input() -> None:
    inp = PipelineInput(product="MyApp", version="2.0")
    assert inp.product == "MyApp"
    assert inp.version == "2.0"
    assert inp.workspace_dir == "."


@pytest.mark.integration
async def test_example_workflow_integration() -> None:
    """Integration test that runs the multi-agent example against a real LLM.

    Requires API credentials. Run with: pytest -m integration
    """
    from dbos import DBOS

    from {{ cookiecutter.package_name }}.example_workflow import example_workflow

    DBOS.launch()
    result = await example_workflow(PipelineInput(product="TestApp", version="1.0"))
    assert result.discovery_notes
    assert result.plan_items
