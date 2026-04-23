"""Helpers for exposing filtered MCP stdio servers to agents.

Define module-level ``FilteredMCPServerStdio`` instances in this module, then
export assembled names for agents to import. Keep ``allowed`` values as base
tool names without any ``tool_prefix``; the prefix is only for the final
agent-visible tool name.
"""

from __future__ import annotations

import os
from collections.abc import AsyncGenerator, Sequence
from contextlib import asynccontextmanager
from typing import Any

from anyio import BrokenResourceError
from anyio.streams.memory import MemoryObjectReceiveStream, MemoryObjectSendStream
from mcp.client.stdio import StdioServerParameters, stdio_client
from mcp.shared.message import SessionMessage
from pydantic_ai import RunContext
from pydantic_ai.mcp import MCPServerStdio
from pydantic_ai.toolsets.abstract import ToolsetTool


class FilteredMCPServerStdio(MCPServerStdio):
    """MCPServerStdio with stderr suppression and tool allowlisting.

    Use this when an agent should see only part of an MCP server's tool surface.
    A typical pattern is one module-level instance per external server, optional
    `CombinedToolset` assembly for read-only access, and `.approval_required()`
    at the agent boundary for write-capable servers.
    """

    allowed: frozenset[str]
    quiet: bool

    def __init__(
        self,
        command: str,
        args: Sequence[str],
        *,
        allowed: frozenset[str] = frozenset(),
        quiet: bool = True,
        **kwargs: Any,
    ) -> None:
        super().__init__(command, args, **kwargs)
        self.allowed = allowed
        self.quiet = quiet

    @asynccontextmanager
    async def client_streams(
        self,
    ) -> AsyncGenerator[
        tuple[
            MemoryObjectReceiveStream[SessionMessage | Exception],
            MemoryObjectSendStream[SessionMessage],
        ]
    ]:
        server = StdioServerParameters(
            command=self.command,
            args=list(self.args),
            env=self.env,
            cwd=self.cwd,
        )
        errlog = open(os.devnull, "w") if self.quiet else None  # noqa: SIM115
        try:
            try:
                async with stdio_client(server=server, errlog=errlog) as (  # type: ignore[arg-type]
                    read_stream,
                    write_stream,
                ):
                    yield read_stream, write_stream
            except* (BrokenResourceError, RuntimeError):
                pass
        except (BrokenResourceError, RuntimeError):
            pass
        finally:
            if errlog:
                errlog.close()

    async def get_tools(
        self,
        ctx: RunContext[object],
    ) -> dict[str, ToolsetTool[object]]:
        all_tools = await super().get_tools(ctx)
        if not self.allowed:
            return all_tools
        return {name: tool for name, tool in all_tools.items() if self._is_allowed(name)}

    async def call_tool(
        self,
        name: str,
        tool_args: dict[str, Any],
        ctx: RunContext[object],
        tool: ToolsetTool[object],
    ) -> Any:
        if self.allowed and not self._is_allowed(name):
            raise PermissionError(f"Tool '{name}' is not in the allowlist.")
        return await super().call_tool(name, tool_args, ctx, tool)

    def _is_allowed(self, tool_name: str) -> bool:
        base = (
            tool_name.removeprefix(f"{self.tool_prefix}_") if self.tool_prefix else tool_name
        )
        return base in self.allowed
