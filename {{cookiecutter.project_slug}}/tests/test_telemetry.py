from __future__ import annotations

from {{ cookiecutter.package_name }}.config import Settings
from {{ cookiecutter.package_name }}.telemetry import _trace_endpoint


def test_trace_endpoint_appends_traces_path() -> None:
    settings = Settings.model_construct(
        otel_exporter_otlp_endpoint="http://localhost:4318"
    )

    assert _trace_endpoint(settings) == "http://localhost:4318/v1/traces"


def test_trace_endpoint_preserves_explicit_traces_path() -> None:
    settings = Settings.model_construct(
        otel_exporter_otlp_endpoint="http://localhost:4318/v1/traces"
    )

    assert _trace_endpoint(settings) == "http://localhost:4318/v1/traces"
