"""Repository management toolset for cloning and switching branches."""

from __future__ import annotations

import asyncio
import os
import subprocess
from pathlib import Path

from pydantic_ai import FunctionToolset, RunContext

from ..models.base_deps import BaseDeps

repo_toolset: FunctionToolset[BaseDeps] = FunctionToolset(
    instructions=(
        "Use `clone_repo`, `list_refs`, and `checkout_ref` to manage git repositories. "
        "All operations work within the workspace directory."
    ),
    metadata={"side_effect_profile": "side-effecting"},
)


async def _run_git(args: list[str], timeout: float = 120) -> tuple[int, str, str]:
    """Run git without interactive prompts and bound total command runtime."""
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    proc = await asyncio.create_subprocess_exec(
        "git",
        *args,
        stdin=subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=env,
    )
    try:
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except TimeoutError:
        proc.kill()
        await proc.wait()
        raise
    return proc.returncode or 0, stdout.decode(), stderr.decode()


@repo_toolset.tool
async def clone_repo(
    ctx: RunContext[BaseDeps],
    url: str,
    ref: str | None = None,
    name: str | None = None,
) -> str:
    """Clone a git repository into the workspace."""
    workspace = Path(ctx.deps.workspace_dir or ".")

    if name is None:
        name = url.rstrip("/").split("/")[-1]
        if name.endswith(".git"):
            name = name[:-4]

    clone_path = workspace / name
    if clone_path.exists():
        return f"Repository already exists at {clone_path}"

    workspace.mkdir(parents=True, exist_ok=True)

    cmd = ["clone", "--depth", "1"]
    if ref:
        cmd.extend(["--branch", ref])
    cmd.extend([url, str(clone_path)])

    try:
        returncode, _, stderr = await _run_git(cmd)
        if returncode != 0:
            error_msg = stderr if stderr else "Unknown error"
            return f"Git clone failed: {error_msg}"
        return f"Successfully cloned {name} to {clone_path}"
    except TimeoutError:
        return f"Git clone timed out after 120 seconds: {url}"


@repo_toolset.tool
async def list_refs(
    ctx: RunContext[BaseDeps],
    repo_name: str,
) -> str:
    """List available branches and tags for a cloned repository."""
    repo_path = Path(ctx.deps.workspace_dir or ".") / repo_name
    if not repo_path.is_dir():
        return f"Error: Repository not found at {repo_path}"

    try:
        branch_cmd = ["-C", str(repo_path), "ls-remote", "--heads", "origin"]
        branch_returncode, branch_stdout, branch_stderr = await _run_git(branch_cmd)
        if branch_returncode != 0:
            error_msg = branch_stderr if branch_stderr else "Unknown error"
            return f"Failed to list branches: {error_msg}"

        tag_cmd = ["-C", str(repo_path), "ls-remote", "--tags", "origin"]
        tag_returncode, tag_stdout, tag_stderr = await _run_git(tag_cmd)
        if tag_returncode != 0:
            error_msg = tag_stderr if tag_stderr else "Unknown error"
            return f"Failed to list tags: {error_msg}"

        branches = []
        for line in branch_stdout.splitlines():
            if line.strip():
                branches.append(line.split("\t")[-1].replace("refs/heads/", ""))

        tags = []
        for line in tag_stdout.splitlines():
            if line.strip() and not line.endswith("^{}"):
                tags.append(line.split("\t")[-1].replace("refs/tags/", ""))

        result = f"Repository: {repo_name}\n\n"
        result += f"Branches ({len(branches)}):\n"
        for branch in sorted(branches):
            result += f"  - {branch}\n"
        result += f"\nTags ({len(tags)}):\n"
        for tag in sorted(tags, reverse=True)[:20]:
            result += f"  - {tag}\n"
        if len(tags) > 20:
            result += f"  ... and {len(tags) - 20} more tags\n"
        return result
    except Exception as e:  # noqa: BLE001
        return f"Failed to list refs: {e}"


@repo_toolset.tool
async def checkout_ref(
    ctx: RunContext[BaseDeps],
    repo_name: str,
    ref: str,
) -> str:
    """Checkout a different branch, tag, or commit in a cloned repository."""
    repo_path = Path(ctx.deps.workspace_dir or ".") / repo_name
    if not repo_path.is_dir():
        return f"Error: Repository not found at {repo_path}"

    try:
        fetch_cmd = ["-C", str(repo_path), "fetch", "origin", ref]
        fetch_returncode, _, fetch_stderr = await _run_git(fetch_cmd)
        if fetch_returncode != 0:
            error_msg = fetch_stderr if fetch_stderr else "Unknown error"
            return f"Git fetch failed: {error_msg}"

        checkout_cmd = ["-C", str(repo_path), "checkout", ref]
        checkout_returncode, _, checkout_stderr = await _run_git(checkout_cmd)
        if checkout_returncode != 0:
            detached_cmd = ["-C", str(repo_path), "checkout", "--detach", "FETCH_HEAD"]
            detached_returncode, _, detached_stderr = await _run_git(detached_cmd)
            if detached_returncode != 0:
                error_msg = detached_stderr or checkout_stderr or "Unknown error"
                return f"Git checkout failed: {error_msg}"

        return f"Successfully checked out {ref} in {repo_name}"
    except TimeoutError:
        return f"Branch checkout timed out after 120 seconds: {ref}"
    except Exception as e:  # noqa: BLE001
        return f"Branch checkout failed: {e}"
