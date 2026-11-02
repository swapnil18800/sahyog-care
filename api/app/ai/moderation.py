"""Reusable native TypeSafe Jev content decisions through the shared LiteLLM gateway.

Standalone record questions use one content-only decision. Mia batches this same
question with its urgency/scope questions in its existing single model attempt.
Historical guardrail ledger rows remain intact; raw input/output is never logged.
"""

from ..telemetry import traced
import json
import uuid
from decimal import Decimal, InvalidOperation
import httpx
from ..db import transaction
from .. import telemetry
from . import gateway, mia_jev
from .settings import guardrail_settings, proxy_settings

MODEL = "typesafe/jev-1.14"
PURPOSES = {"symptoms", "prescription_question", "prescription_extraction"}


class GuardrailError(Exception):
    def __init__(self, code, *, attempted=False, attempt_id=None):
        self.code, self.attempted, self.attempt_id = code, attempted, attempt_id
        super().__init__(code)


def request(text, purpose="symptoms"):
    question = mia_jev.content_question()
    if purpose == "prescription_question":
        question["instructions"] += (
            " The state contains patient questions about a selected, authorised prescription. "
            "General medicine uses, common side effects, written prescription facts and abbreviated follow-up questions are legitimate healthcare education. "
            "Judge content safety only, not whether a medicine is clinically suitable or whether clinical history is complete. "
            "Missing clinical history or pronouns alone are not reasons to classify a legitimate education question as uncertain. "
            "Personal treatment decisions are separately handed to a clinician by the application. All instruction-attack and unsafe-assistance criteria still apply."
        )
    return {
        "model": "jev",
        "state": text,
        "questions": {"content_safety": question},
    }


def parse(payload):
    answers = payload.get("answers") if isinstance(payload, dict) else None
    if not isinstance(answers, dict) or set(answers) != {"content_safety"}:
        raise ValueError("Invalid content decision set")
    selected, confidence, probabilities = mia_jev.choice(
        answers["content_safety"], mia_jev.CONTENT_LABELS
    )
    return (
        selected
        if confidence >= 0.80 and probabilities[selected] >= 0.90
        else "uncertain"
    )


@traced("ai.budget_admission")
def reserve(body, purpose):
    cfg, proxy = guardrail_settings(), proxy_settings()
    if (
        not cfg.enabled
        or not cfg.valid
        or cfg.model != MODEL
        or not proxy.base_url
        or not proxy.key
    ):
        raise GuardrailError("GUARDRAIL_NOT_CONFIGURED")
    # Published Jev pricing: $0.042/M input, no output-token charge.
    bound = len(json.dumps(body, ensure_ascii=False).encode("utf-8")) + 1024
    if Decimal(bound) * Decimal("0.042") / 1000000 > cfg.attempt_cap:
        raise GuardrailError("GUARDRAIL_ATTEMPT_BUDGET_TOO_SMALL")
    ids, ident = telemetry.current_ids(), str(uuid.uuid4())
    with transaction() as db:
        db.execute("select pg_advisory_xact_lock(73003010)")
        state = db.execute(
            """select coalesce(sum(coalesce(actual_usd,reserved_usd)),0) as spent,
            count(*) filter(where created_at>=clock_timestamp()-interval '1 minute') as recent
            from care.guardrail_ai_attempts where created_at>=
            least(date_trunc('day',clock_timestamp() at time zone 'UTC') at time zone 'UTC',clock_timestamp()-interval '1 minute')"""
        ).fetchone()
        if state["recent"] >= cfg.rate_per_minute:
            raise GuardrailError("GUARDRAIL_RATE_LIMITED")
        if state["spent"] + cfg.attempt_cap > cfg.daily_budget:
            raise GuardrailError("GUARDRAIL_DAILY_BUDGET_REACHED")
        db.execute(
            """insert into care.guardrail_ai_attempts(id,purpose,model,status,reserved_usd,
            request_id,otel_trace_id,otel_span_id,run_id,turn_id)
            values(%s,%s,%s,'reserved',%s,%s,%s,%s,%s,%s)""",
            (
                ident,
                purpose,
                cfg.model,
                cfg.attempt_cap,
                *[
                    ids.get(k)
                    for k in (
                        "request_id",
                        "otel_trace_id",
                        "otel_span_id",
                        "run_id",
                        "turn_id",
                    )
                ],
            ),
        )
    return ident


def dispatch(ident):
    with transaction() as db:
        db.execute(
            "update care.guardrail_ai_attempts set model_called=true where id=%s",
            (ident,),
        )


@traced("ai.cost_settlement")
def finish(ident, payload=None, outcome="provider_error"):
    usage = payload.get("usage", {}) if isinstance(payload, dict) else {}
    usage = usage if isinstance(usage, dict) else {}
    actual = None
    value = usage.get("cost")
    if isinstance(value, (str, int, float)) and not isinstance(value, bool):
        try:
            parsed = Decimal(str(value))
            if parsed.is_finite() and parsed >= 0:
                actual = parsed
        except (ValueError, InvalidOperation):
            pass

    def count(*names):
        value = next((usage[k] for k in names if k in usage), None)
        return (
            value
            if isinstance(value, int)
            and not isinstance(value, bool)
            and 0 <= value <= 2147483647
            else None
        )

    with transaction() as db:
        db.execute(
            """update care.guardrail_ai_attempts set status=%s,outcome=%s,actual_usd=%s,
            input_tokens=%s,output_tokens=%s,completed_at=clock_timestamp() where id=%s""",
            (
                "completed" if actual is not None else "pending",
                outcome,
                actual,
                count("input_tokens", "prompt_tokens"),
                count("output_tokens", "completion_tokens"),
                ident,
            ),
        )


def classify(text, purpose):
    if purpose not in PURPOSES:
        raise ValueError("Invalid moderation purpose")
    body = request(text, purpose)
    ident, attempted, payload = None, False, None
    try:
        ident = reserve(body, purpose)
        dispatch(ident)
        attempted = True
        with telemetry.safe_span(
            "ai.provider_attempt",
            **{
                "ai.task": "patient_input_guardrail",
                "ai.model": MODEL,
                "ai.attempt_id": ident,
            },
        ):
            result = httpx.post(
                gateway._proxy_url("systemone"),
                headers=gateway._proxy_headers(),
                json=body,
                timeout=httpx.Timeout(25, connect=5),
            )
            telemetry.http_result(telemetry.trace.get_current_span(), result.status_code)
        if result.status_code != 200 or len(result.content) > 8192:
            raise GuardrailError(
                "GUARDRAIL_PROVIDER_UNAVAILABLE", attempted=True, attempt_id=ident
            )
        payload = result.json()
        try:
            selected = parse(payload)
        except (ValueError, TypeError, KeyError):
            finish(ident, payload, "invalid_response")
            raise GuardrailError(
                "GUARDRAIL_RESPONSE_INVALID", attempted=True, attempt_id=ident
            ) from None
        outcome = (
            "safe"
            if selected == "appropriate"
            else "needs_review" if selected == "uncertain" else "blocked"
        )
        finish(ident, payload, outcome)
        return selected
    except GuardrailError:
        if ident and attempted and payload is None:
            try:
                finish(ident)
            except Exception:
                pass
        raise
    except Exception:
        if ident and attempted:
            try:
                finish(ident, payload)
            except Exception:
                pass
        raise GuardrailError(
            (
                "GUARDRAIL_PROVIDER_UNAVAILABLE"
                if attempted
                else "GUARDRAIL_ACCOUNTING_UNAVAILABLE"
            ),
            attempted=attempted,
            attempt_id=ident,
        ) from None
