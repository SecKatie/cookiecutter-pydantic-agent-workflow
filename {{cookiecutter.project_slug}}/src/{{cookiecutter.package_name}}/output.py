"""Artifact paths and atomic YAML helpers for generated pipeline outputs."""

from __future__ import annotations

from pathlib import Path
from typing import TypeVar, cast

import yaml
from pydantic import BaseModel, ValidationError

from .config import get_settings

ModelT = TypeVar("ModelT", bound=BaseModel)


def runs_dir() -> Path:
    out_dir = get_settings().app_dir.expanduser() / "runs"
    out_dir.mkdir(parents=True, exist_ok=True)
    return out_dir


def run_dir(run_id: str) -> Path:
    out_dir = runs_dir() / run_id
    out_dir.mkdir(parents=True, exist_ok=True)
    return out_dir


def artifact_path(run_id: str, filename: str) -> Path:
    return run_dir(run_id) / filename


def write_yaml_atomic(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f"{path.name}.tmp")
    try:
        _ = tmp_path.write_text(
            yaml.safe_dump(data, default_flow_style=False, sort_keys=False),
            encoding="utf-8",
        )
        _ = tmp_path.replace(path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def write_yaml_model(run_id: str, filename: str, model: BaseModel) -> Path:
    out_path = artifact_path(run_id, filename)
    write_yaml_atomic(out_path, model.model_dump(mode="json"))
    return out_path


def load_yaml_model(path: Path, model_type: type[ModelT]) -> ModelT:
    try:
        loaded = cast(object, yaml.safe_load(path.read_text(encoding="utf-8")))
        return model_type.model_validate(loaded)
    except ValidationError as exc:
        exc.add_note(f"Invalid YAML structure at {path}")
        raise


def load_run_yaml_model(run_id: str, filename: str, model_type: type[ModelT]) -> ModelT:
    path = artifact_path(run_id, filename)
    if not path.exists():
        raise FileNotFoundError(f"{filename} not found at {path}")
    return load_yaml_model(path, model_type)


def validate_stage_prereqs(run_id: str, required_files: tuple[str, ...]) -> None:
    out_dir = run_dir(run_id)
    missing = [name for name in required_files if not (out_dir / name).exists()]
    if missing:
        raise FileNotFoundError(
            f"Missing required artifact(s) for {run_id}: {', '.join(missing)}"
        )
