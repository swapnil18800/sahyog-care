"""Metadata boundaries, propagation and optional-export failure behavior."""

import uuid
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from api.app import telemetry


@pytest.fixture
def capture(monkeypatch):
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    monkeypatch.setattr(telemetry, "provider", lambda: provider)
    yield exporter
    provider.shutdown()


def test_allowlist_drops_untrusted_content_and_exception_messages(capture):
    sensitive = "FICTIONAL PRIVATE SYMPTOM TEXT"
    with pytest.raises(RuntimeError):
        with telemetry.safe_span(
            "ai.provider_attempt",
            **{
                "ai.model": "typesafe/jev-1.14",
                "ai.task": "mia_classification",
                "http.url": "http://secret?text=" + sensitive,
                "gen_ai.prompt": sensitive,
                "ai.reason_code": "unknown",
                "ai.status": sensitive,
            },
        ):
            raise RuntimeError(sensitive)
    spans = capture.get_finished_spans()
    assert len(spans) == 1
    attrs = dict(spans[0].attributes)
    assert attrs["ai.model"] == "typesafe/jev-1.14"
    assert attrs["operation.outcome"] == "error"
    assert (
        "http.url" not in attrs
        and "gen_ai.prompt" not in attrs
        and "ai.status" not in attrs
    )
    assert not spans[0].events
    assert not spans[0].status.description
    assert sensitive not in str(spans[0].to_json())


def test_trace_context_propagates_only_safe_ids(capture):
    rid = str(uuid.uuid4())
    token = telemetry.request_id.set(rid)
    try:
        with telemetry.safe_span("api.request"):
            parent = telemetry.current_ids()
            with telemetry.safe_span("ai.provider_attempt"):
                child = telemetry.current_ids()
                headers = telemetry.outbound_headers()
        assert parent["otel_trace_id"] == child["otel_trace_id"]
        assert parent["otel_span_id"] != child["otel_span_id"]
        assert headers["traceparent"].split("-")[1] == parent["otel_trace_id"]
        assert headers["X-Trace-ID"] == rid
        assert set(headers) == {"traceparent", "X-Trace-ID"}
    finally:
        telemetry.request_id.reset(token)


def test_unregistered_span_names_are_refused():
    with pytest.raises(ValueError):
        with telemetry.safe_span("patient supplied raw question"):
            pass


def test_correlation_is_uuid_only():
    value = str(uuid.uuid4())
    assert telemetry.correlation(value) == value
    assert telemetry.correlation("a patient's name") != "a patient's name"
    assert uuid.UUID(telemetry.correlation(None))


def test_route_template_never_persists_actual_url():
    request = SimpleNamespace(
        scope={"route": SimpleNamespace(path="/api/v1/patients/{pid}/documents")}
    )
    assert telemetry.route_template(request) == "/api/v1/patients/{pid}/documents"
    assert telemetry.route_template(SimpleNamespace(scope={})) == "/unmatched"


def test_metadata_ledger_failure_is_visible_without_exception_leak(
    monkeypatch, capture
):
    from api.app import db

    def unavailable():
        raise RuntimeError("credential in hypothetical driver error")

    monkeypatch.setattr(db, "transaction", unavailable)
    request = SimpleNamespace(method="GET", scope={})
    with telemetry.safe_span("api.request"):
        assert telemetry.record_request(request, 503, 10) is False


def test_exporter_failure_does_not_change_operation_result(monkeypatch):
    from opentelemetry.sdk.trace.export import SpanExporter, SpanExportResult

    class UnavailableCollector(SpanExporter):
        def export(self, spans):
            return SpanExportResult.FAILURE

        def shutdown(self):
            pass

    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(UnavailableCollector()))
    monkeypatch.setattr(telemetry, "provider", lambda: provider)
    with telemetry.safe_span("api.request"):
        result = {"status": "ok"}
    assert result == {"status": "ok"}
    provider.shutdown()
