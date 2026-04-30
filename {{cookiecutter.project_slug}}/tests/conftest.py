from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def mock_anthropic_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """Set a dummy API key so Settings and AnthropicModel can be constructed in tests."""
    monkeypatch.setenv(
        "{{ cookiecutter.package_name | upper }}_ANTHROPIC_API_KEY",
        "sk-ant-test-key",
    )
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-key")
