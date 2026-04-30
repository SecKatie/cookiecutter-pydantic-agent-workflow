from __future__ import annotations

from {{ cookiecutter.package_name }}.tool_profiles import (
    ToolSideEffectProfile,
    tool_side_effect_profile,
)


def test_tool_side_effect_profiles_cover_generated_tools() -> None:
    assert tool_side_effect_profile("list_discovery_notes") is ToolSideEffectProfile.PURE_RECORD
    assert tool_side_effect_profile("read_file") is ToolSideEffectProfile.READ_ONLY
    assert tool_side_effect_profile("clone_repo") is ToolSideEffectProfile.SIDE_EFFECTING
