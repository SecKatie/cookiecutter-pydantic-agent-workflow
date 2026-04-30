from __future__ import annotations

from types import SimpleNamespace
from typing import cast

from pydantic_evals.evaluators import EvaluatorContext

from {{ cookiecutter.package_name }}.evals.example_workflow import (
    EvalMetadata,
    WorkflowShapeEvaluator,
    example_workflow_dataset,
)
from {{ cookiecutter.package_name }}.example_discover_agent import DiscoveryNote
from {{ cookiecutter.package_name }}.example_planner_agent import PlanItem
from {{ cookiecutter.package_name }}.example_workflow import ExampleWorkflowResult
from {{ cookiecutter.package_name }}.models.inputs import PipelineInput


def test_example_workflow_dataset_has_behavioral_contracts() -> None:
    assert example_workflow_dataset.name == "example_workflow"
    assert [case.name for case in example_workflow_dataset.cases] == [
        "basic_product_plan"
    ]

    evaluator_names = {
        evaluator.get_default_evaluation_name()
        for evaluator in example_workflow_dataset.evaluators
    }
    assert {
        "IsInstance",
        "WorkflowShapeEvaluator",
        "ran_discovery_phase",
        "ran_planning_phase",
        "persisted_result",
    } <= evaluator_names


def test_workflow_shape_evaluator_checks_typed_handoff_shape() -> None:
    pipeline_input = PipelineInput(product="Example", version="1.0")
    output = ExampleWorkflowResult(
        discovery_notes={
            "scope-auth": DiscoveryNote(
                id="scope-auth",
                note="Authentication flows need ownership and rollout sequencing.",
            )
        },
        plan_items={
            "plan-auth": PlanItem(
                id="plan-auth",
                plan="Ship auth migration plan.",
            )
        },
    )

    context = cast(
        EvaluatorContext[PipelineInput, ExampleWorkflowResult, EvalMetadata],
        SimpleNamespace(
            inputs=pipeline_input,
            output=output,
            metadata={"purpose": "unit-test"},
        ),
    )
    result = WorkflowShapeEvaluator().evaluate(context)

    assert result == {
        "has_discovery_notes": True,
        "has_plan_items": True,
        "plan_items_have_stable_ids": True,
        "discovery_note_count": 1,
        "plan_item_count": 1,
    }
