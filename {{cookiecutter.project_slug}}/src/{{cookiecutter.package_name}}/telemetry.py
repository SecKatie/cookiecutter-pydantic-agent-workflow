"""Endpoint-gated Logfire and local OpenTelemetry setup."""

from __future__ import annotations

import os

import logfire
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.trace.export import BatchSpanProcessor

from .config import Settings

_configured = False


def _trace_endpoint(settings: Settings) -> str | None:
    if not settings.otel_exporter_otlp_endpoint:
        return None

    endpoint = settings.otel_exporter_otlp_endpoint.rstrip("/")
    if not endpoint.endswith("/v1/traces"):
        endpoint = f"{endpoint}/v1/traces"
    return endpoint


def configure_telemetry(settings: Settings) -> None:
    """Configure Logfire console output and optional local OTLP trace export."""
    global _configured
    if _configured:
        return

    processors = []
    if endpoint := _trace_endpoint(settings):
        os.environ["OTEL_TRACES_EXPORTER"] = "none"
        os.environ["OTEL_LOGS_EXPORTER"] = "none"
        processors.append(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint)))

    logfire.configure(
        send_to_logfire=False,
        service_name=settings.otel_service_name,
        console=logfire.ConsoleOptions(verbose=False),
        metrics=False,
        additional_span_processors=processors,
    )
    logfire.instrument_pydantic_ai(
        include_content=settings.telemetry_include_content,
        include_binary_content=False,
        version=3,
    )
    _configured = True


def reset_telemetry_for_tests() -> None:
    global _configured
    _configured = False
