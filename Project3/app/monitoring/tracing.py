"""OpenTelemetry distributed tracing setup."""

import logging

from app.config import settings

logger = logging.getLogger(__name__)


def configure_tracing() -> None:
    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        resource = Resource.create({"service.name": settings.OTEL_SERVICE_NAME})
        provider = TracerProvider(resource=resource)
        exporter = OTLPSpanExporter(endpoint=settings.OTEL_EXPORTER_OTLP_ENDPOINT)
        provider.add_span_processor(BatchSpanProcessor(exporter))
        trace.set_tracer_provider(provider)

        SQLAlchemyInstrumentor().instrument()
        logger.info("OpenTelemetry tracing configured → %s", settings.OTEL_EXPORTER_OTLP_ENDPOINT)
    except ImportError:
        logger.warning("OpenTelemetry not installed — tracing disabled")
    except Exception as e:
        logger.warning("Tracing setup failed: %s", e)


def get_tracer(name: str = "docai"):
    try:
        from opentelemetry import trace
        return trace.get_tracer(name)
    except ImportError:
        return None
