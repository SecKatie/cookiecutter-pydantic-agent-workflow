from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from {{ cookiecutter.package_name }}.config import get_settings
from {{ cookiecutter.package_name }}.models.example_workflow import DiscoveryNote
from {{ cookiecutter.package_name }}.output import (
    artifact_path,
    load_run_yaml_model,
    load_yaml_model,
    validate_stage_prereqs,
    write_yaml_model,
)


@pytest.fixture(autouse=True)
def isolated_app_dir(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> Generator[None, None, None]:
    monkeypatch.setenv("{{ cookiecutter.package_name | upper }}_APP_DIR", str(tmp_path))
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_write_and_load_yaml_model() -> None:
    note = DiscoveryNote(
        id="scope-auth",
        area="Authentication",
        summary="Authentication flows need review.",
        importance="high",
        suggested_owner="Platform",
    )

    path = write_yaml_model("run-1", "note.yaml", note)

    assert path == artifact_path("run-1", "note.yaml")
    assert load_run_yaml_model("run-1", "note.yaml", DiscoveryNote) == note


def test_load_yaml_model_adds_path_note_on_validation_error(tmp_path: Path) -> None:
    path = tmp_path / "bad.yaml"
    path.write_text(yaml.safe_dump({"id": "scope-auth"}), encoding="utf-8")

    with pytest.raises(ValidationError) as exc_info:
        load_yaml_model(path, DiscoveryNote)

    notes = getattr(exc_info.value, "__notes__", [])
    assert any(str(path) in note for note in notes)


def test_validate_stage_prereqs_reports_missing_files() -> None:
    write_yaml_model(
        "run-1",
        "note.yaml",
        DiscoveryNote(
            id="scope-auth",
            area="Authentication",
            summary="Authentication flows need review.",
            importance="high",
            suggested_owner="Platform",
        ),
    )

    with pytest.raises(FileNotFoundError, match="plan.yaml"):
        validate_stage_prereqs("run-1", ("note.yaml", "plan.yaml"))
