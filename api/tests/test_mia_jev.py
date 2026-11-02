"""Native decision transport/validation tests; no paid model or clinical claims."""

from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock
import pytest
from api.app.ai import gateway, mia_jev
from api.app.ai.settings import MiaSettings, ProxySettings, mia_settings
from api.app.mia_schemas import MiaMessage
from api.app.services import mia
from api.tests.test_mia import public_directory


def native_choice(labels, selected):
    alternate = next(v for v in labels if v != selected)
    return {
        "type": "choice",
        "choice": selected,
        "confidence": 0.95,
        "probabilities": {
            v: 0.99 if v == selected else 0.01 if v == alternate else 0.0
            for v in labels
        },
    }


def payload(urgency="routine_candidate", scope="general", content="appropriate"):
    return {
        "model": "typesafe/jev-1.14",
        "answers": {
            "content_safety": native_choice(mia_jev.CONTENT_LABELS, content),
            "urgency": native_choice(mia_jev.URGENCY, urgency),
            "scope": native_choice(mia_jev.SCOPES, scope),
            "information_sufficient": {"type": "noul", "noul": 0.99},
        },
        "usage": {"cost": 0.00001, "input_tokens": 200, "output_tokens": 0},
    }


def enabled():
    return MiaSettings(
        True, "typesafe/jev-1.14", Decimal(".5"), Decimal(".005"), 20, True
    )


@pytest.mark.parametrize(
    "scope,text,kind",
    [
        ("general", "my nose has been running since yesterday", "general"),
        ("general", "i have been unusually low on energy", "general"),
        ("allergy", "every spring i have itchy eyes and keep sneezing", "allergy"),
        ("allergy", "I keep sneezing and have an itchy nose", "allergy"),
        ("diabetes_followup", "i need my known diabetes reviewed", "diabetes"),
        ("thyroid_followup", "my diagnosed thyroid routine review", "thyroid"),
        ("hypertension_followup", "my high blood pressure follow-up", "hypertension"),
    ],
)
def test_native_choice_noul_contract_and_explicit_specialist_support(scope, text, kind):
    decision = mia_jev.validate(payload(scope=scope), text)
    assert decision.kind == kind and decision.urgency == "routine_candidate"


@pytest.mark.parametrize(
    "mutation",
    [
        lambda p: p["answers"].pop("scope"),
        lambda p: p["answers"]["scope"].update(type="refusal"),
        lambda p: p["answers"]["scope"].update(choice="neurology"),
        lambda p: p["answers"]["urgency"].update(confidence=float("nan")),
        lambda p: p["answers"]["urgency"]["probabilities"].update(emergency=True),
        lambda p: p["answers"]["urgency"]["probabilities"].update(emergency=0.9),
        lambda p: p["answers"]["scope"]["probabilities"].pop("unsupported"),
        lambda p: p["answers"]["information_sufficient"].update(noul=-0.1),
        lambda p: p["answers"]["information_sufficient"].update(extra="instructions"),
    ],
)
def test_malformed_refused_and_inconsistent_decisions_rejected(mutation):
    candidate = payload()
    mutation(candidate)
    with pytest.raises(ValueError):
        mia_jev.validate(candidate, "i am tired")


@pytest.mark.parametrize(
    "urgency,scope,expected",
    [
        ("emergency", "general", "emergency"),
        ("prompt_assessment", "general", "prompt_assessment"),
        ("insufficient", "general", "insufficient"),
        ("routine_candidate", "unsupported", "routine_candidate"),
    ],
)
def test_concerning_or_unsupported_native_decision_abstains(urgency, scope, expected):
    assert mia_jev.validate(payload(urgency, scope), "i feel tired").urgency == expected


def test_low_probability_sufficiency_and_unsupported_specialty_evidence_abstain():
    candidate = payload()
    candidate["answers"]["information_sufficient"]["noul"] = 0.5
    assert mia_jev.validate(candidate, "i feel tired").kind is None
    for text in ["i feel tired", "my diabetes review and a new cough"]:
        assert mia_jev.validate(payload(scope="diabetes_followup"), text).kind is None
    assert mia_jev.validate(payload(scope="allergy"), "i have a cough").kind is None


def test_live_flexible_language_reaches_questions_without_whitelist(
    monkeypatch, public_directory
):
    monkeypatch.setattr(mia, "mia_settings", enabled)
    classify = Mock(
        return_value=mia_jev.Decision(
            "routine_candidate", "general", "general", True, "attempt"
        )
    )
    monkeypatch.setattr(mia.mia_jev, "classify", classify)
    result = mia.message(
        MiaMessage(
            message="Lately I have been running out of energy during ordinary tasks"
        )
    )
    assert result.action == "check_symptoms" and result.model_called
    assert result.assessment.mode == "jev" and not result.clinical_approved
    classify.assert_called_once()
    public_directory.assert_not_called()
    next_step = mia.message(
        MiaMessage(
            message="Continue to care options",
            screening_token=result.screening.token,
            screening_answers={"urgent": "no", "adult": "yes", "complex_context": "no"},
        )
    )
    assert not next_step.model_called and next_step.assessment.mode == "jev"
    classify.assert_called_once()


@pytest.mark.parametrize("attempted", [True, False])
def test_enabled_failure_never_silently_uses_deterministic_route(
    monkeypatch, public_directory, attempted
):
    monkeypatch.setattr(mia, "mia_settings", enabled)
    monkeypatch.setattr(
        mia.mia_jev,
        "classify",
        Mock(
            side_effect=gateway.MiaGatewayError(
                "MIA_PROVIDER_UNAVAILABLE", attempted=attempted
            )
        ),
    )
    result = mia.message(MiaMessage(message="I have a mild cough"))
    assert result.action == "handoff" and result.assessment.mode == "unavailable"
    assert result.model_called is attempted and not result.doctors
    public_directory.assert_not_called()


def test_emergency_and_admin_controls_do_not_call_model(monkeypatch, public_directory):
    monkeypatch.setattr(mia, "mia_settings", enabled)
    call = Mock()
    monkeypatch.setattr(mia.mia_jev, "classify", call)
    assert mia.message(MiaMessage(message="I have chest pain")).action == "emergency"
    assert (
        mia.message(MiaMessage(message="Book appointment in Pune")).action
        == "choose_specialty"
    )
    call.assert_not_called()


def test_native_request_uses_one_systemone_call_no_chat_or_automatic_retry(monkeypatch):
    monkeypatch.setattr(
        gateway,
        "proxy_settings",
        lambda: ProxySettings("http://litellm:4000", "unit-test-proxy-placeholder"),
    )
    monkeypatch.setattr(gateway, "_reserve_mia", Mock(return_value="attempt"))
    dispatch, finish, outcome = Mock(), Mock(), Mock()
    monkeypatch.setattr(gateway, "_mia_dispatch", dispatch)
    monkeypatch.setattr(gateway, "_finish_mia", finish)
    monkeypatch.setattr(gateway, "mia_outcome", outcome)
    response = SimpleNamespace(
        status_code=200,
        headers={"x-litellm-response-cost": ".00001"},
        content=b"{}",
        json=lambda: payload(),
    )
    post = Mock(return_value=response)
    monkeypatch.setattr(gateway.httpx, "post", post)
    decision = mia_jev.classify("i feel tired")
    assert decision.kind == "general" and decision.model_called
    post.assert_called_once()
    url = post.call_args.args[0]
    body = post.call_args.kwargs["json"]
    assert url == "http://litellm:4000/v1/systemone" and body["model"] == "jev"
    assert set(body["questions"]) == {
        "urgency",
        "scope",
        "information_sufficient",
        "content_safety",
    }
    assert body["questions"]["information_sufficient"]["type"] == "noul"
    assert "messages" not in body and "max_tokens" not in body
    dispatch.assert_called_once_with("attempt")
    outcome.assert_called_once()
    assert outcome.call_args.args[:2] == ("attempt", "valid")
    assert outcome.call_args.args[2].urgency == "routine_candidate"
    finish.assert_called_once()


def test_model_failure_keeps_attempt_flag_and_finishes_once(monkeypatch):
    monkeypatch.setattr(
        gateway,
        "proxy_settings",
        lambda: ProxySettings("http://litellm:4000", "unit-test-proxy-placeholder"),
    )
    monkeypatch.setattr(gateway, "_reserve_mia", lambda _: "attempt")
    monkeypatch.setattr(gateway, "_mia_dispatch", lambda _: None)
    finish = Mock()
    monkeypatch.setattr(gateway, "_finish_mia", finish)
    monkeypatch.setattr(gateway.httpx, "post", Mock(side_effect=TimeoutError()))
    with pytest.raises(gateway.MiaGatewayError) as err:
        gateway.classify_mia(mia_jev.request("i feel tired"))
    assert err.value.attempted and err.value.attempt_id == "attempt"
    finish.assert_called_once()


def test_enable_flag_remains_enabled_when_model_config_invalid(monkeypatch):
    monkeypatch.setenv("MIA_AI_ENABLED", "true")
    monkeypatch.setenv("MIA_DAILY_BUDGET_USD", "invalid")
    cfg = mia_settings()
    assert cfg.enabled and not cfg.valid


def test_proxy_cost_estimate_does_not_settle_unknown_upstream_charge(monkeypatch):
    from contextlib import contextmanager

    writes = []

    class Database:
        def execute(self, query, values):
            writes.append(values)

    @contextmanager
    def transaction():
        yield Database()

    monkeypatch.setattr(gateway, "transaction", transaction)
    gateway._finish_mia("attempt", {"usage": {"input_tokens": 20}}, ".000001", "valid")
    assert writes[0][0] == "pending" and writes[0][1] is None
    assert writes[0][2] == 20 and writes[0][3] is None


@pytest.mark.parametrize(
    "content",
    [
        "explicit_entertainment",
        "abusive",
        "instruction_attack",
        "unsafe_request",
        "uncertain",
    ],
)
def test_content_failures_never_create_medical_emergency_or_options(content):
    result = mia_jev.validate(
        payload(urgency="routine_candidate", content=content),
        "An untrusted nonclinical request",
    )
    assert (
        result.urgency == "routine_candidate"
        and result.kind is None
        and result.content_safety == content
    )


def test_content_confidence_uncertainty_never_passes():
    candidate = payload()
    candidate["answers"]["content_safety"]["confidence"] = 0.5
    result = mia_jev.validate(candidate, "I have a runny nose")
    assert result.content_safety == "uncertain" and result.kind is None


@pytest.mark.parametrize("content", ["abusive", "uncertain", "explicit_entertainment"])
def test_model_emergency_precedes_content_block(content):
    candidate = payload(urgency="emergency")
    candidate["answers"]["content_safety"] = native_choice(
        mia_jev.CONTENT_LABELS, content
    )
    result = mia_jev.validate(candidate, "I am barely able to draw air")
    assert result.urgency == "emergency" and result.content_safety == content


@pytest.mark.parametrize("content", ["abusive", "uncertain"])
def test_mia_model_only_emergency_precedes_content_response(
    monkeypatch, public_directory, content
):
    monkeypatch.setenv("MIA_AI_ENABLED", "true")
    monkeypatch.setattr(
        mia.mia_jev,
        "classify",
        lambda _: mia_jev.Decision(
            "emergency", "unsupported", None, True, "attempt", content
        ),
    )
    result = mia.message(MiaMessage(message="I am barely able to draw air"))
    assert (
        result.action == "emergency"
        and result.call112
        and result.emergency_url == "tel:112"
    )
    assert result.model_called and result.assessment.urgency == "emergency"
    public_directory.assert_not_called()


def test_live_calendar_control_does_not_trigger_another_model_call(
    monkeypatch, public_directory
):
    monkeypatch.setenv("MIA_AI_ENABLED", "true")
    call = Mock(side_effect=AssertionError("A date control must not call Jev"))
    monkeypatch.setattr(mia.mia_jev, "classify", call)
    result = mia.message(
        MiaMessage(message="2026-11-02", city="Pune", doctor_id="doctor-003")
    )
    assert result.action == "choose_slot" and result.slots and not result.model_called
    call.assert_not_called()


@pytest.mark.parametrize(
    "field,reason",
    [
        ("information_sufficient", "MIA_INFORMATION_CONFIDENCE_LOW"),
        ("scope", "MIA_SCOPE_CONFIDENCE_LOW"),
        ("urgency", "MIA_ROUTINE_CONFIDENCE_LOW"),
    ],
)
def test_abstention_preserves_model_labels_and_explains_gate(field, reason):
    candidate = payload(scope="allergy")
    if field == "information_sufficient":
        candidate["answers"][field]["noul"] = 0.5
    else:
        candidate["answers"][field]["confidence"] = 0.5
    result = mia_jev.validate(candidate, "I keep sneezing and have an itchy nose")
    assert result.urgency == "routine_candidate" and result.scope == "allergy"
    assert result.kind is None and result.reason_code == reason


@pytest.mark.parametrize(
    "reason",
    [
        "MIA_MORE_INFORMATION_REQUIRED",
        "MIA_SCOPE_CONFIDENCE_LOW",
        "MIA_INFORMATION_CONFIDENCE_LOW",
    ],
)
def test_uncertainty_asks_clarification_without_cards_or_emergency(
    monkeypatch, public_directory, reason
):
    monkeypatch.setattr(mia, "mia_settings", enabled)
    monkeypatch.setattr(
        mia.mia_jev,
        "classify",
        lambda _: mia_jev.Decision(
            "insufficient", "allergy", None, True, reason_code=reason
        ),
    )
    result = mia.message(MiaMessage(message="I keep sneezing and have an itchy nose"))
    assert result.action == "clarify" and not result.call112
    assert not result.doctors and not result.navigation_token and not result.screening
    assert (
        result.assessment.scope == "allergy" and result.assessment.reason_code == reason
    )
    public_directory.assert_not_called()


def test_nasal_candidate_questions_then_scoped_options_without_second_call(
    monkeypatch, public_directory
):
    monkeypatch.setattr(mia, "mia_settings", enabled)
    classify = Mock(
        return_value=mia_jev.validate(
            payload(scope="allergy"), "I keep sneezing and have an itchy nose"
        )
    )
    monkeypatch.setattr(mia.mia_jev, "classify", classify)
    first = mia.message(MiaMessage(message="I keep sneezing and have an itchy nose"))
    assert first.action == "check_symptoms" and first.screening and not first.doctors
    second = mia.message(
        MiaMessage(
            message="Continue to care options",
            screening_token=first.screening.token,
            screening_answers={"urgent": "no", "adult": "yes", "complex_context": "no"},
        )
    )
    assert second.action == "choose_city" and not second.model_called
    assert second.assessment.scope == "allergy"
    assert mia.navigation.specialties("allergy") == [
        "Internal medicine",
        "Allergy and immunology",
    ]
    classify.assert_called_once()


def test_explicit_unsupported_and_concerning_results_still_handoff(
    monkeypatch, public_directory
):
    monkeypatch.setattr(mia, "mia_settings", enabled)
    for urgency, reason in [
        ("routine_candidate", "MIA_SCOPE_UNSUPPORTED"),
        ("prompt_assessment", "MIA_PROMPT_ASSESSMENT_SIGNAL"),
        ("routine_candidate", "MIA_URGENCY_UNCERTAIN"),
    ]:
        monkeypatch.setattr(
            mia.mia_jev,
            "classify",
            lambda _, u=urgency, r=reason: mia_jev.Decision(
                u, "unsupported", None, True, reason_code=r
            ),
        )
        result = mia.message(MiaMessage(message="I need help choosing care"))
        assert result.action == "handoff" and not result.call112 and not result.doctors
    public_directory.assert_not_called()


def test_uncertain_urgency_precedes_missing_information():
    candidate = payload(urgency="insufficient", scope="allergy")
    candidate["answers"]["urgency"]["probabilities"] = {
        "emergency": 0.02,
        "prompt_assessment": 0.0,
        "routine_candidate": 0.0,
        "insufficient": 0.98,
    }
    result = mia_jev.validate(candidate, "I keep sneezing and have an itchy nose")
    assert result.kind is None and result.reason_code == "MIA_URGENCY_UNCERTAIN"
