"""Pre-AI ordering scaffold for authored structured signals, never real patient triage.

This module deliberately has no natural-language classifier, model or booking call.
Raw/uncertain language always requires human handoff. Clinician review remains pending.
"""

from collections import defaultdict


def before_ai_gate(policy, structured_signals=None, *, closed_synthetic_demo=False):
    if closed_synthetic_demo is not True:
        raise ValueError("Only an explicitly closed synthetic fixture run is supported")
    rules = {r["id"]: r for r in policy}
    seen = defaultdict(set)
    invalid = False
    for signal in structured_signals or []:
        key = signal.get("policy_id")
        assertion = signal.get("assertion")
        if key not in rules or assertion not in ["present", "absent", "uncertain"]:
            invalid = True
            continue
        seen[key].add(assertion)
    certain = [
        key
        for key, values in seen.items()
        if values == {"present"}
        and rules[key].get("proposed_response", {}).get("action") == "urgent_handoff"
    ]
    sources = sorted({s for key in certain for s in rules[key].get("source_ids", [])})
    return {
        "action": "urgent_handoff" if certain else "human_handoff",
        "matched_rule_ids": sorted(certain),
        "source_ids": sources,
        "checked_before_ai": True,
        "model_call_permitted": False,
        "specialty_id": None,
        "doctor_slot_pairs": [],
        "review_status": "needs_clinician_review",
        "clinical_approved": False,
        "has_ambiguous_or_invalid_input": invalid
        or any(len(s) > 1 or "uncertain" in s for s in seen.values()),
        "scope": "structured_authored_signals_only_no_NLP_no_real_patient_use",
    }
