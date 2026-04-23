from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, override

from pydantic_ai import RunContext
from pydantic_ai.capabilities import AbstractCapability
from pydantic_ai.capabilities.combined import CombinedCapability
from pydantic_ai.messages import ToolCallPart
from pydantic_ai.tools import ToolDefinition
from pydantic_ai_summarization import ContextManagerCapability, LimitWarnerCapability
from rich.console import Console

from .config import get_flash_model


@dataclass
class ToolLogging(AbstractCapability[object]):
    console: Console = field(default_factory=Console)
    truncate: int = 80

    @override
    async def before_tool_execute(
        self,
        ctx: RunContext[object],
        *,
        call: ToolCallPart,
        tool_def: ToolDefinition,
        args: dict[str, Any],
    ) -> dict[str, Any]:
        _ = ctx, tool_def
        limit = self.truncate
        preview = ", ".join(
            f"{k}={str(v)[: limit - 3] + '...' if len(str(v)) > limit else v}"
            for k, v in args.items()
        )
        self.console.print(f"  [dim]-> {call.tool_name}({preview})[/dim]")
        return args


default_capabilities: CombinedCapability[object] = CombinedCapability(
    capabilities=[
        ToolLogging(),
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
