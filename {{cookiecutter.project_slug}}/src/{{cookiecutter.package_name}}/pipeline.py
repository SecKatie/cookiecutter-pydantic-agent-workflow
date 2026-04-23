from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from typing import TypeVar

from pydantic_ai import Agent
from pydantic_ai.usage import UsageLimits

logger = logging.getLogger(__name__)

T = TypeVar("T")
TDeps = TypeVar("TDeps")


def _unwrap(exc: BaseException) -> BaseException:
    """Unwrap single-exception BaseExceptionGroups (from ``except*``)."""
    while isinstance(exc, BaseExceptionGroup) and len(exc.exceptions) == 1:
        exc = exc.exceptions[0]
    return exc


async def run_with_retries(  # noqa: UP047
    fn: Callable[[], Awaitable[T]],
    *,
    max_retries: int = 3,
    label: str = "",
    catch: type[BaseException] | tuple[type[BaseException], ...] = Exception,
) -> T:
    for attempt in range(1, max_retries + 1):
        try:
            return await fn()
        except BaseException as raw:
            exc = _unwrap(raw)
            if isinstance(exc, (KeyboardInterrupt, SystemExit)):
                raise exc from raw
            if not isinstance(exc, catch):
                raise exc from raw
            if attempt < max_retries:
                logger.warning("%s failed (attempt %d/%d): %s", label, attempt, max_retries, exc)
                continue
            raise exc from raw
    raise AssertionError("unreachable")


async def run_agent(  # noqa: UP047
    agent: Agent[TDeps, str],
    deps_factory: Callable[[], TDeps],
    prompt: str,
    *,
    usage_limits: UsageLimits | None = None,
    max_retries: int = 3,
    label: str = "",
) -> TDeps:
    async def _attempt() -> TDeps:
        deps = deps_factory()
        async with agent:
            _ = await agent.run(prompt, deps=deps, usage_limits=usage_limits)
        return deps

    return await run_with_retries(_attempt, max_retries=max_retries, label=label)
