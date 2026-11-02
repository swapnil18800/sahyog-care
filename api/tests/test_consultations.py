"""Unbillable provider boundary, source-grounding, redaction and audio limits."""

import io
import wave
from decimal import Decimal
import pytest
from fastapi import HTTPException
from api.app.ai import gateway
from api.app.ai.settings import Settings, ProxySettings
from api.app.ai.consultation_workflow import extractive, ground
from api.app.services.consultations import validate_audio, patient_projection, WITHHELD


@pytest.fixture(autouse=True)
def local_proxy_transport(monkeypatch):
    monkeypatch.setattr(
        gateway,
        "proxy_settings",
        lambda: ProxySettings("http://litellm:4000", "unit-test-proxy-placeholder"),
    )


def config(**changes):
    values = dict(
        enabled=True,
        key="unit-test-placeholder",
        transcription_model="google/gemini-2.5-flash-lite",
        soap_model="google/gemini-2.5-flash-lite",
        daily_budget=Decimal("1"),
        attempt_cap=Decimal(".03"),
        max_seconds=600,
        max_bytes=20971520,
    )
    return Settings(**(values | changes))


def test_audio_canonicalisation_and_limits():
    stream = io.BytesIO()
    with wave.open(stream, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(b"\x00\x00" * 16000)
    canonical, duration = validate_audio(stream.getvalue(), "audio/wav")
    assert duration == 1 and canonical.startswith(b"RIFF")
    for raw, mime in [(b"not audio", "audio/wav"), (stream.getvalue(), "audio/webm")]:
        with pytest.raises(HTTPException):
            validate_audio(raw, mime)
    truncated = stream.getvalue()[:-10]
    with pytest.raises(HTTPException):
        validate_audio(truncated, "audio/wav")


def test_extractive_soap_never_invents_objective_assessment_or_orders():
    text = "Patient: I feel tired.\nDoctor: Let us review your previous blood test."
    soap = extractive(text)
    assert soap["subjective"] == text
    assert (
        soap["objective"]
        == soap["assessment_as_stated"]
        == soap["plan_as_stated"]
        == "Not discussed."
    )
    ground({"soap": soap, "transcript": text})
    with pytest.raises(HTTPException):
        ground(
            {
                "soap": soap | {"objective": "Blood pressure is normal."},
                "transcript": text,
            }
        )


def test_redact_medication_in_every_patient_soap_section():
    fields = ["subjective", "objective", "assessment_as_stated", "plan_as_stated"]
    for text in [
        "Take5mg of amlodipine",
        "Use one pill nightly",
        "Metformin",
        "Increase to 4units",
        "Levothyroxine sodium 50mcg",
        "Rx: an unknown agent",
    ]:
        out = patient_projection(
            dict.fromkeys(fields, text), ["Metformin", "Levothyroxine"]
        )
        assert all(v == WITHHELD for v in out.values())
    out = patient_projection(
        dict.fromkeys(fields, "Blood pressure recorded at 120/80 mmHg."), []
    )
    assert (
        out["objective"] == "Blood pressure recorded at 120/80 mmHg."
        and out["plan_as_stated"] == WITHHELD
    )


def test_source_quote_schema_rejects_invented_content(monkeypatch):
    monkeypatch.setattr(
        gateway,
        "run",
        lambda *a, **k: '{"subjective":["I am tired"],"objective":[],"assessment_as_stated":[],"plan_as_stated":[]}',
    )
    assert (
        gateway.classify({}, "test", "Patient: I am tired")["subjective"]
        == "I am tired"
    )
    with pytest.raises(HTTPException):
        gateway.classify({}, "test", "Patient: I feel cold")


@pytest.mark.parametrize(
    "code",
    [
        "AI_PROVIDER_UNAVAILABLE",
        "AI_RESPONSE_INVALID",
        "SOAP_EVIDENCE_INVALID",
        "AI_DAILY_BUDGET_REACHED",
    ],
)
def test_provider_failure_returns_grounded_editable_draft_without_retry(
    monkeypatch, code
):
    from api.app.ai import consultation_workflow
    from unittest.mock import Mock

    monkeypatch.setattr(consultation_workflow, "settings", config)
    classify = Mock(side_effect=HTTPException(503, detail={"code": code}))
    monkeypatch.setattr(gateway, "classify", classify)
    text = "Patient: I feel tired.\nDoctor: We will review your previous report."
    result = consultation_workflow.run({"id": "actor"}, "visit", text)
    assert result["transcript"] == text
    assert result["mode"] == "manual_extractive_provider_fallback"
    assert result["soap"]["subjective"] == text
    assert result["soap"]["plan_as_stated"] == "Not discussed."
    classify.assert_called_once()


def test_draft_does_not_hide_unrelated_errors(monkeypatch):
    from api.app.ai import consultation_workflow
    from unittest.mock import Mock

    monkeypatch.setattr(consultation_workflow, "settings", config)
    monkeypatch.setattr(
        gateway,
        "classify",
        Mock(side_effect=HTTPException(403, detail={"code": "ACCESS_DENIED"})),
    )
    with pytest.raises(HTTPException) as exc:
        consultation_workflow.run({}, "visit", "Patient: Synthetic report.")
    assert exc.value.status_code == 403


def test_provider_payload_no_retry_and_unknown_cost_pending(monkeypatch):
    monkeypatch.setattr(gateway, "settings", config)
    reservations = []
    finished = []
    sent = []
    monkeypatch.setattr(
        gateway, "_reserve", lambda *a: reservations.append(a) or "attempt"
    )
    monkeypatch.setattr(gateway, "_finish", lambda *a: finished.append(a))

    class Response:
        status_code = 200

        def json(self):
            return {
                "choices": [{"message": {"content": "{}"}, "finish_reason": "stop"}],
                "usage": {},
            }

    def post(*args, **kwargs):
        sent.append(kwargs["json"])
        return Response()

    monkeypatch.setattr(gateway.httpx, "post", post)
    assert (
        gateway.run({"id": "a"}, "c", "consultation_soap", "Synthetic transcript", 100)
        == "{}"
    )
    assert len(reservations) == len(sent) == len(finished) == 1
    policy = sent[0]["provider"]
    assert policy["max_price"] == {"prompt": 0.10, "completion": 0.40}
    assert (
        policy["data_collection"] == "deny"
        and policy["require_parameters"]
        and not policy["allow_fallbacks"]
    )
    assert sent[0]["max_tokens"] == 6000


def test_disabled_or_unpriced_routes_cannot_call_provider(monkeypatch):
    monkeypatch.setattr(gateway, "settings", lambda: config(enabled=False))
    with pytest.raises(HTTPException) as err:
        gateway._reserve(
            {}, "c", "consultation_soap", "google/gemini-2.5-flash-lite", 100
        )
    assert err.value.detail["code"] == "LIVE_TRANSCRIPTION_DISABLED"
    monkeypatch.setattr(gateway, "settings", config)
    with pytest.raises(HTTPException) as err:
        gateway._reserve({}, "c", "consultation_soap", "unpriced/model", 100)
    assert err.value.detail["code"] == "AI_MODEL_PRICING_NOT_CONFIGURED"
    with pytest.raises(HTTPException) as err:
        gateway._reserve(
            {}, "c", "consultation_soap", "google/gemini-2.5-flash-lite", 400000
        )
    assert err.value.detail["code"] == "AI_ATTEMPT_BUDGET_TOO_SMALL"


def test_wav_transcription_and_soap_use_one_priced_attempt_each(monkeypatch):
    import base64
    from api.app.ai import consultation_workflow

    monkeypatch.setattr(gateway, "settings", config)
    monkeypatch.setattr(consultation_workflow, "settings", config)
    reservations = []
    finished = []
    sent = []
    monkeypatch.setattr(
        gateway,
        "_reserve",
        lambda *args: reservations.append(args) or "attempt-" + str(len(reservations)),
    )
    monkeypatch.setattr(gateway, "_finish", lambda *args: finished.append(args))
    text = "Patient: I feel tired."

    class Response:
        status_code = 200

        def __init__(self, audio):
            self.audio = audio

        def json(self):
            if self.audio:
                return {
                    "status": "completed",
                    "output": [
                        {
                            "type": "message",
                            "content": [{"type": "output_text", "text": text}],
                        }
                    ],
                    "usage": {"cost": 0.001, "input_tokens": 100, "output_tokens": 6},
                }
            return {
                "choices": [
                    {
                        "message": {
                            "content": '{"subjective":["I feel tired."],"objective":[],"assessment_as_stated":[],"plan_as_stated":[]}'
                        },
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"cost": 0.0001},
            }

    def post(url, **kwargs):
        sent.append((url, kwargs["json"]))
        return Response(url.endswith("/responses"))

    monkeypatch.setattr(gateway.httpx, "post", post)
    raw = io.BytesIO()
    with wave.open(raw, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(b"\x00\x00" * 16000)
    canonical, duration = validate_audio(raw.getvalue(), "audio/wav")
    transcript = gateway.transcribe({"id": "actor"}, "visit", canonical, duration)
    result = consultation_workflow.run({"id": "actor"}, "visit", transcript)
    assert (
        result["soap"]["subjective"] == "I feel tired."
        and result["soap"]["assessment_as_stated"] == "Not discussed."
    )
    assert [a[2] for a in reservations] == [
        "consultation_transcription",
        "consultation_soap",
    ]
    content = sent[0][1]["input"][0]["content"][1]
    assert (
        content["type"] == "input_audio" and content["input_audio"]["format"] == "wav"
    )
    assert base64.b64decode(content["input_audio"]["data"]) == canonical
    assert len(finished) == 2 and sent[0][1]["max_output_tokens"] == 6000
