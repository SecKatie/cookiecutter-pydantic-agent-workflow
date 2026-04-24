from __future__ import annotations

import os
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import cast

from pydantic_ai import RunContext

from {{ cookiecutter.package_name }}.models.base_deps import BaseDeps
from {{ cookiecutter.package_name }}.toolsets.browsing import (
    find_files,
    list_directory,
    read_file,
    search_code,
)
from {{ cookiecutter.package_name }}.toolsets.repo import checkout_ref, clone_repo, list_refs


def _ctx(workspace: Path) -> RunContext[BaseDeps]:
    return cast(
        RunContext[BaseDeps],
        SimpleNamespace(deps=BaseDeps(workspace_dir=str(workspace))),
    )


def _run_git(args: list[str], cwd: Path) -> None:
    subprocess.run(
        [
            "git",
            "-c",
            "commit.gpgsign=false",
            "-c",
            "tag.gpgSign=false",
            "-c",
            "core.hooksPath=/dev/null",
            *args,
        ],
        cwd=cwd,
        check=True,
        capture_output=True,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
        text=True,
        timeout=20,
    )


def _create_source_repo(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    _run_git(["init", "-b", "main"], cwd=path)
    _run_git(["config", "user.name", "Codex Test"], cwd=path)
    _run_git(["config", "user.email", "codex@example.com"], cwd=path)

    readme = path / "README.md"
    readme.write_text("main\n", encoding="utf-8")
    _run_git(["add", "README.md"], cwd=path)
    _run_git(["commit", "-m", "Initial commit"], cwd=path)
    _run_git(["tag", "v1.0.0"], cwd=path)
    _run_git(["checkout", "-b", "release-1.0"], cwd=path)

    readme.write_text("release\n", encoding="utf-8")
    _run_git(["commit", "-am", "Release commit"], cwd=path)
    _run_git(["checkout", "main"], cwd=path)


def _create_bare_remote(source_repo: Path, remote_repo: Path) -> None:
    subprocess.run(
        ["git", "clone", "--bare", str(source_repo), str(remote_repo)],
        check=True,
        capture_output=True,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
        text=True,
        timeout=20,
    )


async def test_browsing_toolset_uses_workspace_relative_paths(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    app_dir = workspace / "src"
    app_dir.mkdir(parents=True)
    app_file = app_dir / "app.py"
    app_file.write_text("def main():\n    return 'ok'\n", encoding="utf-8")

    ctx = _ctx(workspace)

    assert await read_file(ctx, "src/app.py") == "def main():\n    return 'ok'\n"
    assert await list_directory(ctx, ".") == ["src/"]
    assert await find_files(ctx, ".", "**/*.py") == [str(app_file)]
    assert await search_code(ctx, ".", "main") == [f"{app_file}:1: def main():"]


async def test_repo_toolset_clones_and_switches_refs(tmp_path: Path) -> None:
    source_repo = tmp_path / "source"
    remote_repo = tmp_path / "remote.git"
    workspace = tmp_path / "workspace"
    _create_source_repo(source_repo)
    _create_bare_remote(source_repo, remote_repo)

    ctx = _ctx(workspace)

    clone_result = await clone_repo(ctx, url=remote_repo.as_uri(), name="sample")
    assert "Successfully cloned sample" in clone_result

    refs = await list_refs(ctx, repo_name="sample")
    assert "release-1.0" in refs
    assert "v1.0.0" in refs

    checkout_result = await checkout_ref(ctx, repo_name="sample", ref="release-1.0")
    assert checkout_result == "Successfully checked out release-1.0 in sample"
    assert (workspace / "sample" / "README.md").read_text(encoding="utf-8") == "release\n"
