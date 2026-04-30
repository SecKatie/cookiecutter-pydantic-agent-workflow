from __future__ import annotations

from {{ cookiecutter.package_name }}.toolsets.browsing import browsing_toolset
from {{ cookiecutter.package_name }}.toolsets.planning import planning_toolset
from {{ cookiecutter.package_name }}.toolsets.repo import repo_toolset


def test_toolsets_carry_side_effect_profiles() -> None:
    assert browsing_toolset.tools["read_file"].tool_def.metadata == {
        "side_effect_profile": "read-only"
    }
    assert repo_toolset.tools["clone_repo"].tool_def.metadata == {
        "side_effect_profile": "side-effecting"
    }
    assert planning_toolset.tools["list_discovery_notes"].tool_def.metadata == {
        "side_effect_profile": "pure-record"
    }
