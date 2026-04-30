from __future__ import annotations

from {{ cookiecutter.package_name }}.toolsets.browsing import browsing_toolset
from {{ cookiecutter.package_name }}.toolsets.repo import repo_toolset


def test_toolsets_carry_side_effect_profiles() -> None:
    assert browsing_toolset.tools["read_file"].tool_def.metadata == {
        "side_effect_profile": "read-only"
    }
    assert repo_toolset.tools["clone_repo"].tool_def.metadata == {
        "side_effect_profile": "side-effecting"
    }
