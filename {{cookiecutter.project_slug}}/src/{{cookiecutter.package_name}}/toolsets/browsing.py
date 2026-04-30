"""Browsing toolset for navigating cloned repositories and local files."""

from __future__ import annotations

from pathlib import Path

from pydantic_ai import FunctionToolset, RunContext

from ..models.base_deps import BaseDeps

browsing_toolset: FunctionToolset[BaseDeps] = FunctionToolset(
    instructions=(
        "Use `list_directory`, `find_files`, `read_file`, and `search_code` "
        "to explore cloned repositories and local files. "
        "Paths are relative to the workspace directory."
    ),
    metadata={"side_effect_profile": "read-only"},
)


def _resolve_path(ctx: RunContext[BaseDeps], path: str) -> Path:
    """Resolve path relative to the workspace, with fallback to absolute paths."""
    base = Path(ctx.deps.workspace_dir or ".")
    resolved = (base / path).resolve()
    try:
        resolved.relative_to(base.resolve())
        return resolved
    except ValueError:
        return Path(path)


@browsing_toolset.tool
async def read_file(
    ctx: RunContext[BaseDeps],
    path: str,
    start_line: int | None = None,
    end_line: int | None = None,
    max_chars: int = 50_000,
) -> str:
    """Read a text file with optional line ranges and bounded output."""
    p = _resolve_path(ctx, path)
    if not p.is_file():
        return f"Error: {path} is not a file"
    text = p.read_text(errors="replace")
    lines = text.splitlines(keepends=True)
    if start_line is not None or end_line is not None:
        start = (start_line or 1) - 1
        end = end_line or len(lines)
        lines = lines[start:end]
    content = "".join(lines)
    if len(content) > max_chars:
        content = content[:max_chars] + f"\n... truncated at {max_chars} chars"
    return content


@browsing_toolset.tool
async def list_directory(ctx: RunContext[BaseDeps], path: str) -> list[str]:
    """List files and subdirectories at a path."""
    p = _resolve_path(ctx, path)
    if not p.is_dir():
        return [f"Error: {path} is not a directory"]
    return sorted(entry.name + ("/" if entry.is_dir() else "") for entry in p.iterdir())


@browsing_toolset.tool
async def find_files(
    ctx: RunContext[BaseDeps], path: str, pattern: str, max_results: int = 100
) -> list[str]:
    """Find files matching a glob pattern under a directory."""
    p = _resolve_path(ctx, path)
    if not p.is_dir():
        return [f"Error: {path} is not a directory"]
    results: list[str] = []
    for match in p.rglob(pattern):
        results.append(str(match))
        if len(results) >= max_results:
            break
    return results


@browsing_toolset.tool
async def search_code(
    ctx: RunContext[BaseDeps], path: str, query: str, max_results: int = 50
) -> list[str]:
    """Search for a string in files under a directory. Returns matching lines with file paths."""
    p = _resolve_path(ctx, path)
    if not p.is_dir():
        return [f"Error: {path} is not a directory"]
    results: list[str] = []
    for filepath in p.rglob("*"):
        if not filepath.is_file():
            continue
        try:
            for i, line in enumerate(filepath.read_text(errors="replace").splitlines(), 1):
                if query in line:
                    results.append(f"{filepath}:{i}: {line.strip()}")
                    if len(results) >= max_results:
                        return results
        except OSError:
            continue
    return results
