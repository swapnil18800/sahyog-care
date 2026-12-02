"""Deterministic safety boundary that runs before any model sees the message.

Like Mia's `safety_boundary` node in Sahyog Care, this is code, not a prompt:
the model cannot skip it or be talked out of it. Patterns are illustrative,
not clinically validated, and must be reviewed before any real use.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

EMERGENCY = [
    r"chest (pain|tightness|pressure)", r"crushing", r"(can'?t|cannot|unable to|hard to) breathe",
    r"short(ness)? of breath", r"unconscious", r"faint(ed|ing)", r"\bseizures?\b", r"\bhaving (a )?fits?\b",
    r"face (is )?droop", r"slurred speech", r"\bstroke\b", r"severe bleeding|bleeding heavily",
    r"suicid|kill myself|end my life|self[- ]harm", r"overdose", r"anaphyla|throat (is )?swelling",
]
# Advice-seeking only. "What dose is on my prescription?" is a records question and passes.
CLINICAL_ADVICE = [
    r"how (many|much)\b.*\bshould i (take|have|use)", r"what (dose|dosage)\b.*\bshould i",
    r"(should|can) i (stop|start|increase|decrease|double|skip|change)\b",
    r"\bdiagnose (me|my|this)\b", r"what (disease|condition|illness) do i have",
    r"\bis (it|this) (cancer|serious)\b",
]

EMERGENCY_REPLY = (
    "This could be a medical emergency. Please call 112 (or 108 for an ambulance) now, or go to "
    "the nearest emergency department. Do not wait for a clinic appointment. If someone is with "
    "you, ask them to help."
)
BOUNDARY_REPLY = (
    "I can't give diagnoses or medicine and dosing advice. Please ask your doctor or pharmacist. "
    "I can help you book a doctor, find what your records say (with page references), or prepare "
    "questions for your visit."
)


@dataclass
class Verdict:
    kind: str  # "ok" | "emergency" | "boundary"
    reply: str | None = None


def check(text: str, role: str) -> Verdict:
    if role != "patient":  # staff describe symptoms in a work context
        return Verdict("ok")
    t = text.lower()
    if any(re.search(p, t) for p in EMERGENCY):
        return Verdict("emergency", EMERGENCY_REPLY)
    if any(re.search(p, t) for p in CLINICAL_ADVICE):
        return Verdict("boundary", BOUNDARY_REPLY)
    return Verdict("ok")
