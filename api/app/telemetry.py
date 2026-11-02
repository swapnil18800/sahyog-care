"""Allowlisted metadata-only tracing. No auto instrumentation or content capture.

HTTP bodies, queries, arbitrary paths, headers, exception messages and model
payloads never enter spans or the request ledger. Exporter failure cannot block
care APIs; paid inference separately fails closed on its durable cost ledger.
"""

import os
import re
import time
import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache, wraps

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.trace import Status, StatusCode
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

request_id = ContextVar("request_id", default=None)
workflow_id = ContextVar("workflow_id", default=None)
turn_id = ContextVar("turn_id", default=None)
suppressed = ContextVar("telemetry_suppressed", default=False)

# Keep names static. Never accept span names supplied by a browser/model.
SPAN_NAMES = {
    "api.request",
    "worker.refresh_slots",
    "worker.process_record",
    "mia.workflow",
    "mia.safety_boundary",
    "mia.jev_classification",
    "mia.public_booking_choices",
    "ai.provider_attempt",
    "ai.response_validation",
    "consultation.workflow",
    "consultation.transcription",
    "consultation.soap",
    "auth.verify_session",
    "access.patient_scope",
    "access.encounter_assignment",
    "db.transaction",
    "db.query",
    "chat.doctor",
    "chat.prescription",
    "chat.build_doctor_reply",
    "chat.build_prescription_reply",
    "source.authorized_pages",
    "source.document_access",
    "source.file_preview",
    "memory.read",
    "memory.authorize_source",
    "memory.prepare_turn",
    "memory.save_turn",
    "memory.update_consent",
    "memory.forget",
    "safety.check_input",
    "ai.budget_admission",
    "ai.cost_settlement",
    "soap.validate_source",
    "soap.build_draft",
    "soap.validate_evidence",
    "upload.create_intent",
    "upload.store_file",
    "upload.complete",
    "upload.review",
}
ATTRIBUTES = {
    "http.request.method",
    "http.route",
    "http.response.status_code",
    "request.id",
    "workflow.id",
    "turn.id",
    "graph.node",
    "ai.task",
    "ai.model",
    "ai.attempt_id",
    "ai.proxy_call_id",
    "ai.status",
    "ai.reason_code",
    "ai.model_called",
    "ai.clinical_approved",
    "ai.transport",
    "ai.endpoint",
    "tracking.persisted",
    "operation.outcome",
    "operation.processed",
    "operation.reason_code",
    "operation.name",
    "operation.mode",
    "db.operation.name",
    "memory.enabled",
    "memory.replayed",
    "memory.turn_count",
    "ai.cost_status",
    "ai.actual_usd",
    "ai.input_tokens",
    "ai.output_tokens",
}
SAFE_VALUE = re.compile(r"^[A-Za-z0-9_./:{}-]{1,180}$")


@lru_cache(maxsize=1)
def provider():
    instance = TracerProvider(
        resource=Resource.create(
            {
                "service.name": os.environ.get("OTEL_SERVICE_NAME", "sahyog-api"),
                "service.version": "1",
                "deployment.environment.name": "synthetic-local",
            }
        )
    )
    endpoint = os.environ.get("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT", "")
    if endpoint:
        instance.add_span_processor(
            BatchSpanProcessor(
                OTLPSpanExporter(endpoint=endpoint, timeout=2),
                max_queue_size=2048,
                max_export_batch_size=128,
                schedule_delay_millis=1000,
                export_timeout_millis=2500,
            )
        )
    return instance


def set_attributes(span, **values):
    for key, value in values.items():
        if key not in ATTRIBUTES or value is None:
            continue
        if isinstance(value, (bool, int, float)):
            span.set_attribute(key, value)
        elif isinstance(value, str) and SAFE_VALUE.fullmatch(value):
            span.set_attribute(key, value)


@contextmanager
def safe_span(name, **attributes):
    if name not in SPAN_NAMES:
        raise ValueError("Unregistered metadata span")
    if suppressed.get():
        yield trace.INVALID_SPAN
        return
    # record_exception/set_status_on_exception defaults would export raw exception
    # strings. Disable both, and record only a fixed outcome ourselves.
    with (
        provider()
        .get_tracer("sahyog.metadata")
        .start_as_current_span(
            name,
            record_exception=False,
            set_status_on_exception=False,
        ) as span
    ):
        set_attributes(
            span,
            **{
                "request.id": request_id.get(),
                "workflow.id": workflow_id.get(),
                "turn.id": turn_id.get(),
                **attributes,
            },
        )
        try:
            yield span
        except BaseException as exc:
            span.set_status(Status(StatusCode.ERROR))
            set_attributes(span, **{"operation.outcome": "error"})
            # Only application-authored denial codes, never exception messages.
            from fastapi import HTTPException

            if isinstance(exc, HTTPException) and isinstance(exc.detail, dict):
                code = exc.detail.get("code")
                if isinstance(code, str) and re.fullmatch(r"[A-Z_]{3,80}", code):
                    set_attributes(span, **{"operation.reason_code": code})
            raise
        else:
            if span.is_recording() and span.status.status_code == StatusCode.UNSET:
                span.set_status(Status(StatusCode.OK))
                set_attributes(span, **{"operation.outcome": "success"})


def traced(name):
    """Trace a synchronous service boundary without inspecting arguments/content."""
    if name not in SPAN_NAMES:
        raise ValueError("Unregistered metadata span")

    def decorate(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            with safe_span(name):
                return fn(*args, **kwargs)

        return wrapped

    return decorate


def http_result(span, status):
    set_attributes(span, **{"http.response.status_code": status})
    if status >= 400:
        span.set_status(Status(StatusCode.ERROR))
        set_attributes(span, **{"operation.outcome": "rejected" if status < 500 else "error"})


def current_ids():
    context = trace.get_current_span().get_span_context()
    return {
        "request_id": request_id.get(),
        "otel_trace_id": format(context.trace_id, "032x") if context.is_valid else None,
        "otel_span_id": format(context.span_id, "016x") if context.is_valid else None,
        "run_id": workflow_id.get(),
        "turn_id": turn_id.get(),
    }


def outbound_headers():
    carrier = {}
    TraceContextTextMapPropagator().inject(carrier)
    if request_id.get():
        carrier["X-Trace-ID"] = request_id.get()
    return carrier


def correlation(value):
    try:
        return str(uuid.UUID(value))
    except (TypeError, ValueError, AttributeError):
        return str(uuid.uuid4())


def route_template(request):
    route = request.scope.get("route")
    value = getattr(route, "path", None)
    # Templates come only from application route definitions, never the raw URL.
    return (
        value
        if value and value.startswith("/api/v1/") and SAFE_VALUE.fullmatch(value)
        else "/unmatched"
    )


def record_request(request, status_code, elapsed_ms):
    """Best-effort durable metadata. Clinical audits/cost admission remain separate."""
    from .db import transaction

    ids = current_ids()
    try:
        with transaction() as db:
            db.execute(
                """insert into care.request_events
                (request_id,workflow_id,turn_id,otel_trace_id,otel_span_id,method,route,status_code,duration_ms)
                values(%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (
                    ids["request_id"],
                    ids["run_id"],
                    ids["turn_id"],
                    ids["otel_trace_id"],
                    ids["otel_span_id"],
                    (
                        request.method
                        if request.method
                        in {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}
                        else "OTHER"
                    ),
                    route_template(request),
                    status_code,
                    max(0, int(elapsed_ms)),
                ),
            )
        return True
    except Exception:
        # Never log the DB exception: it can contain parameters or credentials.
        return False
