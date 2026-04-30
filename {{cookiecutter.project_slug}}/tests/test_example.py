from __future__ import annotations

import pytest
from dbos import SetWorkflowID
from pydantic import ValidationError

from {{ cookiecutter.package_name }}.agents.discovery_agent import DiscoveryDeps
from {{ cookiecutter.package_name }}.agents.planning_agent import PlanningDeps
from {{ cookiecutter.package_name }}.models.example_workflow import (
    DiscoveryNote,
    DiscoveryOutput,
    ExampleWorkflowResult,
    PlanItem,
    PlanningOutput,
)
from {{ cookiecutter.package_name }}.models.inputs import PipelineInput


@pytest.fixture
def pipeline_input() -> PipelineInput:
    return PipelineInput(product="TestProduct", version="1.0")


@pytest.fixture
def discovery_note() -> DiscoveryNote:
    return DiscoveryNote(
        id="scope-auth",
        area="Authentication",
        summary="Authentication flows need ownership and rollout sequencing.",
        importance="high",
        suggested_owner="Platform Security",
        open_question="Do we need a migration period for legacy clients?",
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
        discovery_notes={discovery_note.id: discovery_note},
    )


def test_discovery_deps_initialization(discovery_deps: DiscoveryDeps) -> None:
    assert discovery_deps.pipeline_input.product == "TestProduct"
    assert discovery_deps.workspace_dir == "."


def test_planning_deps_initialization(planning_deps: PlanningDeps) -> None:
    assert set(planning_deps.discovery_notes) == {"scope-auth"}


def test_discovery_note_model(discovery_note: DiscoveryNote) -> None:
    assert discovery_note.id == "scope-auth"
    assert discovery_note.importance == "high"
    assert discovery_note.suggested_owner == "Platform Security"


def test_plan_item_model() -> None:
    item = PlanItem(
        id="plan-auth",
        title="Ship auth migration plan",
        description="Define rollout steps and owners for auth changes.",
        priority="p0",
        owner="Platform Security",
        source_note_ids=["scope-auth"],
        depends_on=["plan-metrics"],
    )
    assert item.id == "plan-auth"
    assert item.priority == "p0"
    assert item.source_note_ids == ["scope-auth"]
    assert item.depends_on == ["plan-metrics"]


def test_example_workflow_result(discovery_note: DiscoveryNote) -> None:
    item = PlanItem(
        id="plan-auth",
        title="Ship auth migration plan",
        description="Define rollout steps and owners for auth changes.",
        priority="p0",
        owner="Platform Security",
        source_note_ids=["scope-auth"],
    )
    result = ExampleWorkflowResult(
        discovery_notes={discovery_note.id: discovery_note},
        plan_items={item.id: item},
    )
    assert len(result.discovery_notes) == 1
    assert len(result.plan_items) == 1
    assert result.plan_items["plan-auth"].source_note_ids == ["scope-auth"]


def test_agent_output_models(discovery_note: DiscoveryNote) -> None:
    item = PlanItem(
        id="plan-auth",
        title="Ship auth migration plan",
        description="Define rollout steps and owners for auth changes.",
        priority="p0",
        owner="Platform Security",
        source_note_ids=["scope-auth"],
    )

    assert DiscoveryOutput(notes=[discovery_note]).notes[0].id == "scope-auth"
    assert PlanningOutput(plan_items=[item]).plan_items[0].id == "plan-auth"


def test_discovery_output_requires_unique_note_ids(discovery_note: DiscoveryNote) -> None:
    duplicate = discovery_note.model_copy()

    with pytest.raises(ValidationError, match="Discovery note ids must be unique"):
        DiscoveryOutput(notes=[discovery_note, duplicate])


def test_planning_output_requires_consistent_plan_ids() -> None:
    item = PlanItem(
        id="plan-auth",
        title="Ship auth migration plan",
        description="Define rollout steps and owners for auth changes.",
        priority="p0",
        owner="Platform Security",
        source_note_ids=["scope-auth"],
        depends_on=["plan-missing"],
    )

    with pytest.raises(
        ValidationError,
        match="Plan item dependencies must reference known plan item ids",
    ):
        PlanningOutput(plan_items=[item])


def test_plan_item_requires_source_note_ids() -> None:
    with pytest.raises(ValidationError):
        PlanItem(
            id="plan-auth",
            title="Ship auth migration plan",
            description="Define rollout steps and owners for auth changes.",
            priority="p0",
            owner="Platform Security",
            source_note_ids=[],
        )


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
    from {{ cookiecutter.package_name }}.dbos_runtime import launch_dbos
    from {{ cookiecutter.package_name }}.workflows import (
        DurableRunRequest,
        durable_run_id,
        run_example_workflow,
    )

    request = DurableRunRequest(
        pipeline_input=PipelineInput(product="TestApp", version="1.0")
    )
    launch_dbos()
    with SetWorkflowID(durable_run_id(request)):
        result = await run_example_workflow(request)
    assert result.result.discovery_notes
    assert result.result.plan_items
