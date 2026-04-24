from __future__ import annotations

from dataclasses import dataclass


@dataclass(kw_only=True)
class BaseDeps:
    """Base dependencies for agents that need workspace-aware shared toolsets."""

    workspace_dir: str = "."
