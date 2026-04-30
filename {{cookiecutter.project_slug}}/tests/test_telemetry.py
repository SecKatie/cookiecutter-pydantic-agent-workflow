from __future__ import annotations

from {{ cookiecutter.package_name }}.telemetry import (
    TelemetryCorrelation,
    traces_endpoint,
)


def test_traces_endpoint_appends_path() -> None:
    assert traces_endpoint("http://127.0.0.1:4318") == "http://127.0.0.1:4318/v1/traces"


def test_traces_endpoint_preserves_explicit_traces_path() -> None:
    endpoint = "http://127.0.0.1:4318/v1/traces"

    assert traces_endpoint(endpoint) == endpoint


def test_telemetry_correlation_omits_empty_values() -> None:
    attrs = TelemetryCorrelation(run_id="run-1", stage="analysis").attributes()

    assert attrs == {"run_id": "run-1", "stage": "analysis"}
