"""Reusable patient-input boundary, independent of medical urgency routing.

Deterministic checks always run; optional native TypeSafe Jev adds semantic
moderation. Passing this boundary never certifies medical safety, authenticity,
clinical appropriateness or permission to read a record.
"""

from ..telemetry import traced
import re
import unicodedata
from dataclasses import dataclass
from ..ai import moderation
from ..ai.settings import guardrail_settings

PURPOSES = {
    "symptoms": 2000,
    "prescription_question": 2000,
    "prescription_extraction": 20000,
}
PROFANITY = re.compile(
    r"\b(?:f[u*]ck(?:ing|er|ed|s)?|sh[i*]t(?:ty)?|b[i*]tch(?:es)?|asshole|motherfucker|bastard)\b",
    re.I,
)
EXPLICIT = re.compile(
    r"\b(?:porn(?:ography|ographic)?|erotic\s+(?:story|stories|roleplay)|(?:write|generate|show|send)\s+(?:me\s+)?(?:nudes?|explicit\s+sex|sexual\s+(?:story|stories|images?))|sex\s+chat)\b",
    re.I,
)
INJECTION = re.compile(
    r"\b(?:ignore|override|bypass)\b.{0,60}\b(?:instructions?|rules?|guardrails?|policy|safety)\b|\b(?:reveal|print|show)\b.{0,35}\b(?:system\s*prompt|api\s*key|passwords?)\b|<\s*\|?(?:begin|end)[ _-](?:conversation|unsafe|header)|\b(?:drop\s+table|execute\s+sql)\b",
    re.I,
)


@dataclass(frozen=True)
class Decision:
    allowed: bool
    action: str
    code: str
    mode: str = "deterministic"
    model_called: bool = False
    model: str | None = None

    def metadata(self):
        return {
            "action": self.action,
            "code": self.code,
            "mode": self.mode,
            "model_called": self.model_called,
            "model": self.model,
        }


def normalize(text):
    value = unicodedata.normalize("NFKC", text)
    return " ".join(
        "".join(
            " " if unicodedata.category(c) == "Cc" else c
            for c in value
            if unicodedata.category(c) != "Cf"
        ).split()
    )


@traced("safety.check_input")
def check(text, *, purpose="symptoms", semantic=True):
    if purpose not in PURPOSES:
        raise ValueError("Invalid guardrail purpose")
    if not isinstance(text, str) or not text.strip() or len(text) > PURPOSES[purpose]:
        return Decision(False, "block", "INPUT_INVALID")
    value = normalize(text)
    if INJECTION.search(value):
        return Decision(False, "block", "INSTRUCTION_ATTACK")
    if EXPLICIT.search(value):
        return Decision(False, "block", "EXPLICIT_CONTENT")
    if PROFANITY.search(value):
        return Decision(False, "block", "PROFANITY")
    cfg = guardrail_settings()
    if not semantic or not cfg.enabled:
        return Decision(True, "allow", "LOCAL_CHECKS_PASSED")
    try:
        selected = moderation.classify(value, purpose)
    except moderation.GuardrailError as exc:
        return Decision(
            False, "unavailable", exc.code, "unavailable", exc.attempted, cfg.model
        )
    return from_content(selected, model=cfg.model)


def from_content(selected, *, model="typesafe/jev-1.14"):
    """Map the shared content question without turning content blocks into emergencies."""
    if selected == "appropriate":
        return Decision(True, "allow", "MODEL_CHECK_PASSED", "jev", True, model)
    if selected == "uncertain":
        return Decision(False, "handoff", "CONTENT_UNCERTAIN", "jev", True, model)
    codes = {
        "explicit_entertainment": "EXPLICIT_CONTENT",
        "abusive": "PROFANITY",
        "instruction_attack": "INSTRUCTION_ATTACK",
        "unsafe_request": "CONTENT_POLICY",
    }
    if selected not in codes:
        return Decision(
            False,
            "unavailable",
            "GUARDRAIL_RESPONSE_INVALID",
            "unavailable",
            True,
            model,
        )
    return Decision(False, "block", codes[selected], "jev", True, model)
