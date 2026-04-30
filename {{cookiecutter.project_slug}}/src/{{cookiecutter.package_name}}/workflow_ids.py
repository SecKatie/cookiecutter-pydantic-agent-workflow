"""Stable identifiers for durable workflow execution."""

from __future__ import annotations

import hashlib
import json
from typing import Any

STATE_SCHEMA_VERSION = "{{ cookiecutter.project_slug }}-workflow-v1"


def run_key(
    subject: str,
    *,
    options: dict[str, Any] | None = None,
    freshness: dict[str, Any] | None = None,
) -> str:
    """Build a deterministic run key from stable run inputs."""
    payload = {
        "subject": subject,
        "options": options or {},
        "freshness": freshness or {},
        "state_schema_version": STATE_SCHEMA_VERSION,
    }
    encoded = json.dumps(payload, sort_keys=True, default=str).encode()
    digest = hashlib.sha256(encoded).hexdigest()
    return f"{{ cookiecutter.cli_name }}:{subject}:{digest[:24]}"


def stage_workflow_id(run_key_value: str, stage_name: str) -> str:
    return f"{run_key_value}:stage:{stage_name}"


def agent_workflow_id(run_key_value: str, agent_name: str, *, label: str = "") -> str:
    label_suffix = f":{label}" if label else ""
    return f"{run_key_value}:agent:{agent_name}{label_suffix}"
