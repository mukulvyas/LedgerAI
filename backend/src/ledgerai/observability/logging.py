"""Structured JSON logging with PII redaction and OpenTelemetry tracing helpers."""
import logging
from typing import Any

import structlog
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider

from ledgerai.guardrails.redaction import redact_mapping

_CONFIGURED = False


def _redact_processor(_logger: Any, _method_name: str, event_dict: dict[str, Any]) -> dict[str, Any]:
    return redact_mapping(event_dict)


def configure_observability(service_name: str = "ledgerai") -> None:
    """Configure structlog JSON logging and OpenTelemetry tracer provider once."""
    global _CONFIGURED
    if _CONFIGURED:
        return
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            _redact_processor,
            structlog.processors.JSONRenderer(),
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )
    provider = TracerProvider()
    trace.set_tracer_provider(provider)
    _CONFIGURED = True


def get_logger(name: str = "ledgerai") -> structlog.stdlib.BoundLogger:
    configure_observability()
    return structlog.get_logger(name)  # type: ignore[no-any-return]


def get_tracer(name: str = "ledgerai") -> trace.Tracer:
    configure_observability()
    return trace.get_tracer(name)
