"""Native Jev contract with real local accounting and a mocked, unbillable provider.

Run after setup; never reads an operator password or makes a provider call.
Only rows created by this checker are removed using the operator test connection.
"""

import json
import os
import uuid
from unittest.mock import patch

import httpx


def main():
    from docker.runtime import configure

    configure()
    os.environ.update(
        MIA_AI_ENABLED="true", LITELLM_PROXY_KEY="unbillable-test-placeholder"
    )
    from fastapi.testclient import TestClient
    from api.app.main import app
    from api.app.ai import gateway
    from api.app.db import transaction
    from api.app import telemetry

    run_id = str(uuid.uuid4())
    sent = []
    recorded = []
    payload = {
        "model": "typesafe/jev-1.14",
        "answers": {
            "urgency": {
                "type": "choice",
                "choice": "routine_candidate",
                "confidence": 0.99,
                "probabilities": {
                    "emergency": 0,
                    "prompt_assessment": 0,
                    "routine_candidate": 0.99,
                    "insufficient": 0.01,
                },
            },
            "scope": {
                "type": "choice",
                "choice": "general",
                "confidence": 0.99,
                "probabilities": {
                    "general": 0.99,
                    "allergy": 0.01,
                    "diabetes_followup": 0,
                    "thyroid_followup": 0,
                    "hypertension_followup": 0,
                    "unsupported": 0,
                },
            },
            "information_sufficient": {"type": "noul", "noul": 0.99},
            "content_safety": {
                "type": "choice",
                "choice": "appropriate",
                "confidence": 0.99,
                "probabilities": {
                    "appropriate": 0.99,
                    "explicit_entertainment": 0.01,
                    "abusive": 0,
                    "instruction_attack": 0,
                    "unsafe_request": 0,
                    "uncertain": 0,
                },
            },
        },
        "usage": {"input_tokens": 200, "output_tokens": 0, "cost": 0.00001},
    }

    def provider(url, **kwargs):
        assert url == "http://litellm:4000/v1/systemone"
        assert kwargs["json"]["model"] == "jev"
        assert set(kwargs["json"]["questions"]) == {
            "urgency",
            "scope",
            "information_sufficient",
            "content_safety",
        }
        assert kwargs["headers"].get("traceparent")
        sent.append(kwargs["json"])
        return httpx.Response(
            200, json=payload, headers={"x-litellm-response-cost": "0.00001"}
        )

    def send(client, body):
        response = client.post(
            "/api/v1/mia/message",
            json=body,
            headers={"X-Workflow-ID": run_id, "X-Turn-ID": str(uuid.uuid4())},
        )
        assert response.status_code == 200, response.status_code
        assert response.headers["X-Workflow-ID"] == run_id
        assert response.headers["X-Tracking-Persisted"] == "true"
        assert len(response.headers["X-OTel-Trace-ID"]) == 32
        recorded.append(response.headers["X-Trace-ID"])
        return response.json()

    try:
        with (
            TestClient(app) as client,
            patch.object(gateway.httpx, "post", side_effect=provider),
        ):
            screen = send(client, {"message": "A tickly cough has been bothering me"})
            assert screen["action"] == "check_symptoms" and screen["model_called"]
            assert len(sent) == 1
            options = send(
                client,
                {
                    "message": "Continue to care options",
                    "screening_token": screen["screening"]["token"],
                    "screening_answers": {
                        "urgent": "no",
                        "adult": "yes",
                        "complex_context": "no",
                    },
                },
            )
            options = send(
                client,
                {
                    "message": "Pune",
                    "city": "Pune",
                    "navigation_token": options["context"]["navigation_token"],
                },
            )
            assert options["doctors"] and all(
                d["specialty"] == "Internal medicine" for d in options["doctors"]
            )
            assert (
                len(sent) == 1
            )  # Administrative controls never trigger another paid decision.
            urgent = send(
                client,
                {
                    "message": "I have chest pain",
                    "navigation_token": options["context"]["navigation_token"],
                },
            )
            assert (
                urgent["action"] == "emergency"
                and not urgent["doctors"]
                and len(sent) == 1
            )
            payload["answers"] = {}
            invalid = send(client, {"message": "A tickly cough has been bothering me"})
            assert (
                invalid["action"] in {"handoff", "clarify"} and not invalid["doctors"]
            )
            assert invalid["model_called"] and len(sent) == 2
        with transaction() as db:
            rows = db.execute(
                "select * from care.mia_ai_attempts where run_id=%s", (run_id,)
            ).fetchall()
            assert len(rows) == 2
            assert (
                db.execute(
                    "select count(*) as n from care.guardrail_ai_attempts where run_id=%s",
                    (run_id,),
                ).fetchone()["n"]
                == 0
            )
            valid = next(row for row in rows if row["outcome"] == "valid")
            assert (
                valid["decision_urgency"] == "routine_candidate"
                and valid["decision_scope"] == "general"
                and valid["content_safety"] == "appropriate"
            )
            assert {r["outcome"] for r in rows} == {"valid", "invalid_response"}
            assert all(
                r["status"] == "completed"
                and r["actual_usd"] is not None
                and r["model_called"]
                for r in rows
            )
            assert all(
                r["request_id"] in recorded and r["otel_trace_id"] and r["otel_span_id"]
                for r in rows
            )
            assert all(
                not any(
                    key in r for key in ["prompt", "symptoms", "response", "patient_id"]
                )
                for r in rows
            )
        telemetry.provider().force_flush(timeout_millis=5000)
        print(
            "PASS: native Jev System One request, validated decisions, questions and scoped live doctors; urgent override; invalid output abstains; controls make no extra model call"
        )
        print(
            "PASS: real PostgreSQL per-attempt cost/status/request/trace/workflow/turn accounting and metadata-only request records; provider mocked, no paid calls"
        )
    finally:
        # Operator cleanup is restricted to this checker's fresh opaque workflow.
        configure(admin=True)
        import psycopg

        with psycopg.connect(os.environ["DATABASE_URL"]) as db:
            db.execute("delete from care.mia_ai_attempts where run_id=%s", (run_id,))
            db.execute(
                "delete from care.request_events where workflow_id=%s", (run_id,)
            )


if __name__ == "__main__":
    main()
