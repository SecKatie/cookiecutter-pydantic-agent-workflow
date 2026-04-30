"""Tool side-effect classifications for durable replay and review."""

from __future__ import annotations

from enum import StrEnum


class ToolSideEffectProfile(StrEnum):
    PURE_RECORD = "pure-record"
    READ_ONLY = "read-only"
    SIDE_EFFECTING = "side-effecting"


TOOL_SIDE_EFFECT_PROFILES: dict[str, ToolSideEffectProfile] = {
    "list_discovery_notes": ToolSideEffectProfile.PURE_RECORD,
    "read_file": ToolSideEffectProfile.READ_ONLY,
    "list_directory": ToolSideEffectProfile.READ_ONLY,
    "find_files": ToolSideEffectProfile.READ_ONLY,
    "search_code": ToolSideEffectProfile.READ_ONLY,
    "clone_repo": ToolSideEffectProfile.SIDE_EFFECTING,
    "list_refs": ToolSideEffectProfile.SIDE_EFFECTING,
    "checkout_ref": ToolSideEffectProfile.SIDE_EFFECTING,
}


def tool_side_effect_profile(tool_name: str) -> ToolSideEffectProfile:
    return TOOL_SIDE_EFFECT_PROFILES[tool_name]
