"""Pydantic Evals dataset for the generated example workflow."""

from __future__ import annotations

from pydantic_evals import Case, Dataset
from pydantic_evals.evaluators import (
    Evaluator,
    EvaluatorContext,
    HasMatchingSpan,
    IsInstance,
)
from pydantic_evals.reporting import EvaluationReport

from ..example_workflow import ExampleWorkflowResult, example_workflow
from ..models.inputs import PipelineInput

EvalMetadata = dict[str, str]


class WorkflowShapeEvaluator(Evaluator[PipelineInput, ExampleWorkflowResult, EvalMetadata]):
    """Check workflow-level output contracts that should survive prompt edits."""

    def evaluate(
        self,
        ctx: EvaluatorContext[PipelineInput, ExampleWorkflowResult, EvalMetadata],
    ) -> dict[str, bool | int]:
        return {
            "has_discovery_notes": bool(ctx.output.discovery_notes),
            "has_plan_items": bool(ctx.output.plan_items),
            "plan_items_have_stable_ids": all(
                item.id == item_id for item_id, item in ctx.output.plan_items.items()
            ),
            "discovery_note_count": len(ctx.output.discovery_notes),
            "plan_item_count": len(ctx.output.plan_items),
        }


async def run_example_workflow_case(
    pipeline_input: PipelineInput,
) -> ExampleWorkflowResult:
    """Run one eval case through the same durable workflow as the CLI."""
    return await example_workflow(pipeline_input)


example_workflow_dataset: Dataset[
    PipelineInput,
    ExampleWorkflowResult,
    EvalMetadata,
] = Dataset(
    name="example_workflow",
    cases=[
        Case(
            name="basic_product_plan",
            inputs=PipelineInput(
                product="Example",
                version="1.0",
                workspace_dir=".",
            ),
            metadata={"purpose": "smoke-test generated multi-agent workflow"},
        ),
    ],
    evaluators=[
        IsInstance(type_name="ExampleWorkflowResult"),
        WorkflowShapeEvaluator(),
        HasMatchingSpan(
            query={"name_contains": "example.discover"},
            evaluation_name="ran_discovery_phase",
        ),
        HasMatchingSpan(
            query={"name_contains": "example.plan"},
            evaluation_name="ran_planning_phase",
        ),
        HasMatchingSpan(
            query={"name_contains": "example.persist_result"},
            evaluation_name="persisted_result",
        ),
    ],
)


async def run_example_eval(
    *,
    progress: bool = True,
) -> EvaluationReport[PipelineInput, ExampleWorkflowResult, EvalMetadata]:
    """Run the example workflow eval dataset and return the report."""
    return await example_workflow_dataset.evaluate(
        run_example_workflow_case,
        name="example_workflow",
        max_concurrency=1,
        progress=progress,
    )


__all__ = [
    "WorkflowShapeEvaluator",
    "example_workflow_dataset",
    "run_example_eval",
    "run_example_workflow_case",
]
