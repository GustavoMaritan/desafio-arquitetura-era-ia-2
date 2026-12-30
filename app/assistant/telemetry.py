"""Traces da aplicação, exportados por OTLP/HTTP para o OpenTelemetry Collector."""

import json
from contextlib import contextmanager

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.trace import Span, SpanKind, Status, StatusCode

from . import config


def setup() -> None:
    resource = Resource.create({"service.name": config.OTEL_SERVICE_NAME,
                                "deployment.environment.name": config.APP_ENV})
    provider = TracerProvider(resource=resource)
    exporter = OTLPSpanExporter(endpoint=f"{config.OTEL_EXPORTER_OTLP_ENDPOINT}/v1/traces")
    provider.add_span_processor(BatchSpanProcessor(exporter, schedule_delay_millis=1000))
    trace.set_tracer_provider(provider)


tracer = trace.get_tracer("assistant")


@contextmanager
def span(name: str, kind: SpanKind = SpanKind.INTERNAL, **attributes):
    """Um span por etapa. Do erro vai só o tipo: a mensagem de uma exceção pode carregar conteúdo."""
    attributes = {key.replace("__", "."): value for key, value in attributes.items()}
    with tracer.start_as_current_span(name, kind=kind, attributes=attributes, record_exception=False,
                                      set_status_on_exception=False) as current:
        try:
            yield current
        except Exception as error:
            current.set_attribute("error.type", type(error).__name__)
            current.set_status(Status(StatusCode.ERROR))
            raise


def capture(current: Span, key: str, content) -> None:
    """Único caminho para gravar conteúdo no trace. Quem decide é config.CAPTURE_CONTENT."""
    if config.CAPTURE_CONTENT:
        current.set_attribute(key, content if isinstance(content, str) else json.dumps(content, ensure_ascii=False))
