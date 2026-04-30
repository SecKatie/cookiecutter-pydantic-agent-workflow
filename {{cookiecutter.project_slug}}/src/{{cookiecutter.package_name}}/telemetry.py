"""Endpoint-gated Logfire and local OpenTelemetry setup."""

from __future__ import annotations

import os
from collections.abc import Generator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass

import logfire
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.trace import ReadableSpan, SpanProcessor
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SpanExporter, SpanExportResult

from .config import Settings

LOGFIRE_SPAN_TYPE = "logfire.span_type"

_configured_signature: tuple[str, str] | None = None


class RealSpanOnlyExporter(SpanExporter):
    """Forward completed spans, not Logfire pending/log trace records."""

    def __init__(self, wrapped: SpanExporter) -> None:
        self.wrapped = wrapped

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        return self.wrapped.export(
            [
                span
                for span in spans
                if (span.attributes or {}).get(LOGFIRE_SPAN_TYPE) in (None, "span")
            ]
        )

    def shutdown(self) -> None:
        self.wrapped.shutdown()

    def force_flush(self, timeout_millis: int = 30000) -> bool:
        return self.wrapped.force_flush(timeout_millis)


def traces_endpoint(base_endpoint: str) -> str:
    base = base_endpoint.rstrip("/")
    return base if base.endswith("/v1/traces") else f"{base}/v1/traces"


def configure_telemetry(settings: Settings) -> None:
    """Configure Logfire console output and optional local OTLP trace export."""
    global _configured_signature

    endpoint = settings.otel_exporter_otlp_endpoint or ""
    signature = (endpoint, settings.otel_service_name)
    if _configured_signature == signature:
        return
    if _configured_signature is not None:
        return

    processors: list[SpanProcessor] = []
    if endpoint:
        os.environ["OTEL_TRACES_EXPORTER"] = "none"
        os.environ["OTEL_LOGS_EXPORTER"] = "none"
        processors.append(
            BatchSpanProcessor(
                RealSpanOnlyExporter(OTLPSpanExporter(endpoint=traces_endpoint(endpoint)))
            )
        )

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
    _configured_signature = signature


def reset_telemetry_for_tests() -> None:
    global _configured_signature
    _configured_signature = None


@dataclass(frozen=True)
class TelemetryCorrelation:
    run_id: str | None = None
    stage: str | None = None
    agent_name: str | None = None
    tool_name: str | None = None
    dbos_workflow_id: str | None = None
    dbos_step_id: str | None = None

    def attributes(self) -> dict[str, str]:
        return {
            key: value
            for key, value in {
                "run_id": self.run_id,
                "stage": self.stage,
                "agent_name": self.agent_name,
                "tool_name": self.tool_name,
                "dbos.workflow_id": self.dbos_workflow_id,
                "dbos.step_id": self.dbos_step_id,
            }.items()
            if value
        }


@contextmanager
def telemetry_span(
    message_template: str,
    *,
    correlation: TelemetryCorrelation | None = None,
    span_name: str | None = None,
    **attributes: object,
) -> Generator[None, None, None]:
    span_attributes: dict[str, object] = {}
    if correlation is not None:
        span_attributes.update(correlation.attributes())
    span_attributes.update(attributes)
    with logfire.span(
        message_template,
        _span_name=span_name,
        **span_attributes,  # pyright: ignore[reportArgumentType]
    ):
        yield


@contextmanager
def dbos_telemetry_span(
    workflow_id: str,
    message_template: str,
    *,
    correlation: TelemetryCorrelation | None = None,
    span_name: str | None = None,
    **attributes: object,
) -> Generator[None, None, None]:
    """Assign a DBOS workflow id and emit a correlated telemetry span."""
    from dbos import SetWorkflowID

    with SetWorkflowID(workflow_id), telemetry_span(
        message_template,
        correlation=correlation,
        span_name=span_name,
        **attributes,
    ):
        yield
