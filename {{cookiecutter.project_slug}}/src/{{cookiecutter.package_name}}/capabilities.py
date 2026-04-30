from __future__ import annotations

from pydantic_ai.capabilities.combined import CombinedCapability
from pydantic_ai_summarization import ContextManagerCapability, LimitWarnerCapability

from .config import get_flash_model

default_capabilities: CombinedCapability[object] = CombinedCapability(
    capabilities=[
        ContextManagerCapability(
            max_tokens=140_000,
            compress_threshold=0.85,
            max_tool_output_tokens=8_000,
            summarization_model=get_flash_model(),
            keep=("messages", 10),
        ),
        LimitWarnerCapability(max_iterations=200),
    ]
)
