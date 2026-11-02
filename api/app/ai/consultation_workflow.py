"""Bounded LangGraph draft pipeline; durable snapshots belong to the visit service.

No cross-patient or automatic long-term memory. Each future node can reuse the same
scoped state and gateway without moving authorization or publication into a model.
"""

from ..telemetry import traced
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from langsmith import tracing_context
from fastapi import HTTPException
from ..errors import deny
from . import gateway
from .settings import settings

FIELDS = ("subjective", "objective", "assessment_as_stated", "plan_as_stated")


class DraftState(TypedDict, total=False):
    actor: dict
    consultation_id: str
    transcript: str
    soap: dict[str, str]
    mode: str


@traced("soap.validate_source")
def validate(state):
    text = state["transcript"].strip()
    if not text or len(text) > 40000 or "\x00" in text:
        deny("INVALID_TRANSCRIPT", 422)
    return {"transcript": text}


def extractive(transcript):
    # A no-key draft is transparent sorting of explicitly labelled text, not inference.
    result = {k: [] for k in FIELDS}
    labels = {
        "subjective": "subjective",
        "objective": "objective",
        "assessment": "assessment_as_stated",
        "assessment_as_stated": "assessment_as_stated",
        "plan": "plan_as_stated",
        "plan_as_stated": "plan_as_stated",
    }
    for line in transcript.splitlines():
        if not line.strip():
            continue
        prefix, sep, text = line.partition(":")
        key = labels.get(prefix.strip().lower()) if sep else None
        if key:
            if text.strip():
                result[key].append(text.strip())
        else:
            result["subjective"].append(line.strip())
    out = {
        key: "\n".join(parts) if parts else "Not discussed."
        for key, parts in result.items()
    }
    if any(len(v) > 12000 for v in out.values()):
        deny("SOAP_SECTION_TOO_LONG", 422)
    return out


@traced("soap.build_draft")
def draft(state):
    if settings().enabled:
        try:
            soap = gateway.classify(
                state["actor"], state["consultation_id"], state["transcript"]
            )
            mode = "openrouter_source_quotes"
        except HTTPException as exc:
            code = exc.detail.get("code") if isinstance(exc.detail, dict) else None
            if code not in {
                "AI_PROVIDER_UNAVAILABLE",
                "AI_RESPONSE_INVALID",
                "SOAP_EVIDENCE_INVALID",
                "AI_GATEWAY_NOT_CONFIGURED",
                "AI_MODEL_PRICING_NOT_CONFIGURED",
                "AI_ATTEMPT_BUDGET_TOO_SMALL",
                "AI_DAILY_BUDGET_REACHED",
            }:
                raise
            # No second paid attempt, fabricated source or relaxed grounding.
            # The original attempt retains its existing accounting reservation.
            soap = extractive(state["transcript"])
            mode = "manual_extractive_provider_fallback"
    else:
        soap = extractive(state["transcript"])
        mode = "manual_extractive_no_inference"
    return {"soap": soap, "mode": mode}


@traced("soap.validate_evidence")
def ground(state):
    for value in state["soap"].values():
        if value == "Not discussed.":
            continue
        if any(line and line not in state["transcript"] for line in value.splitlines()):
            deny("SOAP_EVIDENCE_INVALID", 502)
    return {}


_builder = StateGraph(DraftState)
_builder.add_node("validate_source", validate)
_builder.add_node("build_soap", draft)
_builder.add_node("validate_evidence", ground)
_builder.add_edge(START, "validate_source")
_builder.add_edge("validate_source", "build_soap")
_builder.add_edge("build_soap", "validate_evidence")
_builder.add_edge("validate_evidence", END)
_graph = _builder.compile()


def run(actor, consultation_id, transcript):
    # No callbacks or external tracing receive raw state/source text.
    with tracing_context(enabled=False):
        return _graph.invoke(
            {
                "actor": actor,
                "consultation_id": consultation_id,
                "transcript": transcript,
            },
            config={"recursion_limit": 5, "callbacks": []},
        )
