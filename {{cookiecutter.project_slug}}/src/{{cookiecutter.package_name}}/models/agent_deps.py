from __future__ import annotations

from dataclasses import dataclass, field

from .base_deps import BaseDeps
from .example_workflow import DiscoveryNote
from .inputs import PipelineInput


@dataclass(kw_only=True)
class DiscoveryDeps(BaseDeps):
    """Dependencies available to the discovery agent and its toolsets."""

    pipeline_input: PipelineInput


@dataclass(kw_only=True)
class PlanningDeps:
    """Dependencies available to the planning agent and its toolsets."""

    pipeline_input: PipelineInput
    discovery_notes: dict[str, DiscoveryNote] = field(default_factory=dict)
