from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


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
    source_note_ids: list[str] = Field(default_factory=list)
    depends_on: list[str] = Field(default_factory=list)


class DiscoveryOutput(BaseModel):
    notes: list[DiscoveryNote] = Field(default_factory=list)


class PlanningOutput(BaseModel):
    plan_items: list[PlanItem] = Field(default_factory=list)


class ExampleWorkflowResult(BaseModel):
    discovery_notes: dict[str, DiscoveryNote] = Field(default_factory=dict)
    plan_items: dict[str, PlanItem] = Field(default_factory=dict)
