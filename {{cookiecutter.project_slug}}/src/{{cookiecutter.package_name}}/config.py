from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import AliasChoices, Field
from pydantic_ai.models.anthropic import AnthropicModel
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    model_config = {
        "env_prefix": "{{ cookiecutter.package_name | upper }}_",
        "env_file": ".env",
        "env_file_encoding": "utf-8",
    }

    model_name: str = "claude-opus-4-6"
    flash_model_name: str = "claude-sonnet-4-6"
    vertex_project_id: str | None = None
    vertex_region: str = "global"
    vertex_credentials_path: Path | None = None
    app_dir: Path = Field(
        default_factory=lambda: Path.home() / ".{{ cookiecutter.package_name }}"
    )
    dbos_database_path: Path | None = None
    dbos_run_admin_server: bool = True
    dbos_queue_concurrency: int = 1
    otel_exporter_otlp_endpoint: str | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "OTEL_EXPORTER_OTLP_ENDPOINT",
            "{{ cookiecutter.package_name | upper }}_OTEL_EXPORTER_OTLP_ENDPOINT",
        ),
    )
    otel_service_name: str = Field(
        default="{{ cookiecutter.project_slug }}-local",
        validation_alias=AliasChoices(
            "OTEL_SERVICE_NAME",
            "{{ cookiecutter.package_name | upper }}_OTEL_SERVICE_NAME",
        ),
    )
    telemetry_include_content: bool = False

    @property
    def effective_dbos_database_path(self) -> Path:
        return self.dbos_database_path or self.app_dir / "dbos.sqlite"

    @property
    def telemetry_enabled(self) -> bool:
        return bool(self.otel_exporter_otlp_endpoint)


@lru_cache
def get_settings() -> Settings:
    return Settings()


def _build_model(model_name: str) -> AnthropicModel:
    from anthropic import (
        AsyncAnthropicVertex,  # pyright: ignore[reportPrivateImportUsage]
    )
    from pydantic_ai.providers.anthropic import AnthropicProvider

    settings = get_settings()
    kwargs: dict[str, Any] = {
        "region": settings.vertex_region,
        "project_id": settings.vertex_project_id,
    }
    if settings.vertex_credentials_path:
        from google.oauth2 import service_account

        kwargs["credentials"] = service_account.Credentials.from_service_account_file(
            str(settings.vertex_credentials_path),
            scopes=["https://www.googleapis.com/auth/cloud-platform"],
        )
    client = AsyncAnthropicVertex(**kwargs)
    provider = AnthropicProvider(anthropic_client=client)
    return AnthropicModel(model_name, provider=provider)


def get_model() -> AnthropicModel:
    return _build_model(get_settings().model_name)


def get_flash_model() -> AnthropicModel:
    return _build_model(get_settings().flash_model_name)
