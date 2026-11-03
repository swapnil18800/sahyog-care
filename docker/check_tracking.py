"""No-paid-call checks for request metadata and actual proxy trace propagation."""

import json
import os
import time
import uuid
import httpx


def _trace(client, trace_id, *, proxy=False):
    for _ in range(30):
        response = client.get("http://jaeger:16686/api/traces/" + trace_id)
        if response.status_code == 200:
            data = response.json().get("data", [])
            if data and data[0].get("spans"):
                services = {
                    process["serviceName"]
                    for process in data[0].get("processes", {}).values()
                }
                if not proxy or "sahyog-litellm" in services:
                    return data[0]
        time.sleep(0.25)
    raise AssertionError("Metadata trace not exported to the local collector/Jaeger")


def check_tracking(client, passed):
    from api.app.db import transaction
    from api.app import telemetry

    run, turn = str(uuid.uuid4()), str(uuid.uuid4())
    result = client.get("/health", headers={"X-Workflow-ID": run, "X-Turn-ID": turn})
    assert result.status_code == 200
    request_id = result.headers["X-Trace-ID"]
    trace_id = result.headers["X-OTel-Trace-ID"]
    assert result.headers["X-Tracking-Persisted"] == "true"
    assert result.headers["X-Workflow-ID"] == run
    assert result.headers["X-Turn-ID"] == turn
    assert len(trace_id) == 32 and len(request_id) == 36
    with transaction() as db:
        row = db.execute(
            "select * from care.request_events where request_id=%s", (request_id,)
        ).fetchone()
    assert row and str(row["workflow_id"]) == run and str(row["turn_id"]) == turn
    assert row["otel_trace_id"] == trace_id and row["route"] == "/api/v1/health"
    assert row["status_code"] == 200 and row["duration_ms"] >= 0
    with httpx.Client(timeout=10) as traces:
        api_trace = _trace(traces, trace_id)
        # Request spans are renamed "<METHOD> <route>"; operation.name keeps the kind.
        assert any(
            s["operationName"] == "api.request"
            or any(
                t["key"] == "operation.name" and t["value"] == "api.request"
                for t in s["tags"]
            )
            for s in api_trace["spans"]
        )
    passed(
        "every API call returns request/workflow/turn/OTel IDs and persists allowlisted route metadata; real API spans reach Jaeger"
    )

    # Local auth rejection proves distributed trace propagation without any
    # provider call or credentials. The sentinel must never reach stored spans.
    sentinel = "FICTIONAL_PRIVATE_PROMPT_SENTINEL_NOT_FOR_LOGGING"
    prior_endpoint = os.environ.get("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT")
    prior_service = os.environ.get("OTEL_SERVICE_NAME")
    os.environ["OTEL_EXPORTER_OTLP_TRACES_ENDPOINT"] = (
        "http://otel-collector:4318/v1/traces"
    )
    os.environ["OTEL_SERVICE_NAME"] = "sahyog-tracking-check"
    telemetry.provider.cache_clear()
    token = telemetry.request_id.set(str(uuid.uuid4()))
    try:
        with telemetry.safe_span("api.request"):
            with telemetry.safe_span(
                "ai.provider_attempt",
                **{"ai.model": "typesafe/jev-1.14", "ai.task": "metadata_test"},
            ):
                ids = telemetry.current_ids()
                with httpx.Client(timeout=10) as local:
                    rejected = local.post(
                        "http://litellm:4000/v1/systemone",
                        headers={
                            **telemetry.outbound_headers(),
                            "Authorization": "Bearer deliberately-invalid-local-test-key",
                        },
                        json={"model": "jev", "state": sentinel, "questions": {}},
                    )
                assert rejected.status_code in {400, 401, 403, 422}
        assert telemetry.provider().force_flush(timeout_millis=5000)
        with httpx.Client(timeout=10) as traces:
            exported = _trace(traces, ids["otel_trace_id"], proxy=True)
        serialized = json.dumps(exported)
        assert sentinel not in serialized
        assert "deliberately-invalid-local-test-key" not in serialized
        names = {s["operationName"] for s in exported["spans"]}
        assert {"api.request", "ai.provider_attempt"} <= names
        assert len(exported["processes"]) >= 2
        # No raw URL, headers, messages or exception event payloads survive.
        allowed = telemetry.ATTRIBUTES
        for span in exported["spans"]:
            assert not span.get("logs")
            for tag in span.get("tags", []):
                assert tag["key"] in allowed | {
                    "span.kind",
                    "otel.status_code",
                    "internal.span.format",
                    "error",
                    "otel.scope.name",
                    "otel.scope.version",
                }
        passed(
            "actual LiteLLM proxy auth rejection nests in the caller's OTel trace; sentinel prompt/key and content events are absent in Jaeger; no upstream inference"
        )
    finally:
        telemetry.request_id.reset(token)
        for name, value in [
            ("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT", prior_endpoint),
            ("OTEL_SERVICE_NAME", prior_service),
        ]:
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
