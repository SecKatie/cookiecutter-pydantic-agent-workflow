from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator


class DiscoveryNote(BaseModel):
    id: str
    area: str
    summary: str
    importance: Literal["low", "medium", "high"]
    suggested_owner: str
    open_question: str | None = None


class PlanItem(BaseModel):
    id: str
    title: str
    description: str
    priority: Literal["p0", "p1", "p2"]
    owner: str
    source_note_ids: list[str] = Field(default_factory=list, min_length=1)
    depends_on: list[str] = Field(default_factory=list)


class DiscoveryOutput(BaseModel):
    notes: list[DiscoveryNote] = Field(default_factory=list, min_length=1)

    @model_validator(mode="after")
    def require_unique_note_ids(self) -> DiscoveryOutput:
        note_ids = [note.id for note in self.notes]
        if len(note_ids) != len(set(note_ids)):
            raise ValueError("Discovery note ids must be unique.")
        return self


class PlanningOutput(BaseModel):
    plan_items: list[PlanItem] = Field(default_factory=list, min_length=1)

    @model_validator(mode="after")
    def require_consistent_plan_ids(self) -> PlanningOutput:
        item_ids = [item.id for item in self.plan_items]
        if len(item_ids) != len(set(item_ids)):
            raise ValueError("Plan item ids must be unique.")

        known_ids = set(item_ids)
        unknown_dependencies = sorted(
            {
                dependency_id
                for item in self.plan_items
                for dependency_id in item.depends_on
                if dependency_id not in known_ids
            }
        )
        if unknown_dependencies:
            raise ValueError(
                "Plan item dependencies must reference known plan item ids: "
                + ", ".join(unknown_dependencies)
            )
        return self


class ExampleWorkflowResult(BaseModel):
    discovery_notes: dict[str, DiscoveryNote] = Field(default_factory=dict)
    plan_items: dict[str, PlanItem] = Field(default_factory=dict)
