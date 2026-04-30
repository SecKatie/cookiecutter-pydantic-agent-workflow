from __future__ import annotations

from pydantic import BaseModel, Field

from .example_discover_agent import DiscoveryNote
from .example_planner_agent import PlanItem


class ExampleWorkflowResult(BaseModel):
    discovery_notes: dict[str, DiscoveryNote] = Field(default_factory=dict)
    plan_items: dict[str, PlanItem] = Field(default_factory=dict)

    def summary(self) -> str:
        return (
            f"{len(self.discovery_notes)} discovery notes, "
            f"{len(self.plan_items)} plan items."
        )

    def plan_item_summaries(self) -> list[str]:
        return [
            f"[{item.priority}] {item.id}: {item.title}"
            for item in sorted(self.plan_items.values(), key=lambda plan_item: plan_item.id)
        ]


__all__ = [
    "ExampleWorkflowResult",
]
