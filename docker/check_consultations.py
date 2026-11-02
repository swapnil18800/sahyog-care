"""Real HTTP and PostgreSQL consultation boundaries; no billable calls."""

import hashlib
import json
import io
import wave
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from unittest.mock import patch
import psycopg
from api.app.db import transaction
from api.app.ai import gateway
from api.app.services import consultations
from api.app.ai.settings import Settings


def check_consultations(client, tokens, passed):
    doctor = tokens["clinician@sahyog.demo"]
    patient = tokens["patient@sahyog.demo"]
    front = tokens["frontdesk@sahyog.demo"]
    assert client.get("/doctor/workspace").status_code == 401
    for headers in [
        patient,
        front,
        tokens["caregiver@sahyog.demo"],
        tokens["audit@sahyog.demo"],
    ]:
        assert client.get("/doctor/workspace", headers=headers).status_code == 403
    for period in ["today", "tomorrow", "upcoming"]:
        response = client.get(
            "/doctor/workspace", headers=doctor, params={"period": period}
        )
        assert response.status_code == 200
        board = response.json()
        assert board["period"] == period and not board["transcription_enabled"]
        assert all(
            item["doctor_name"] == "Dr Meera Iyer" for item in board["appointments"]
        )
    marker = "consultation-check-journey-v1"
    with transaction() as db:
        existing = db.execute(
            "select id from care.appointments where idempotency_key=%s and state='booked'",
            (marker,),
        ).fetchone()
    if existing:
        appointment = existing["id"]
    else:
        directory = client.get("/directory").json()["items"]
        slot = next(
            s["id"] for d in directory if d["id"] == "doctor-003" for s in d["slots"]
        )
        booking = client.post(
            "/bookings",
            headers=patient,
            json={
                "patient_id": "patient-001",
                "slot_id": slot,
                "idempotency_key": marker,
            },
        ).json()
        appointment = booking["id"]
    endpoint = "/doctor/appointments/" + appointment
    summary = client.get(endpoint + "/summary", headers=doctor)
    assert (
        summary.status_code == 200
        and summary.json()["patient"]["display_name"] == "Arjun Rao"
    )
    assert summary.json()["conditions"] and summary.json()["prescriptions"]
    assert (
        client.get(
            endpoint + "/summary", headers=tokens["other-clinician@sahyog.demo"]
        ).status_code
        == 403
    )
    assert client.get(endpoint + "/summary", headers=front).status_code == 403
    assert (
        client.post(
            endpoint + "/consultations/start",
            headers=doctor,
            json={"recording_consent": False},
        ).status_code
        == 422
    )
    visit = client.post(
        endpoint + "/consultations/start",
        headers=doctor,
        json={"recording_consent": True},
    ).json()
    path = "/doctor/consultations/" + visit["id"]
    if visit["state"] == "signed":
        assert client.get(path, headers=front).status_code == 403
        assert (
            client.get(path, headers=tokens["other-clinician@sahyog.demo"]).status_code
            == 403
        )
        own = client.get("/patient/consultations", headers=patient).json()["items"]
        assert any(
            n["id"] == visit["id"] and n["medication_instructions_withheld"]
            for n in own
        )
        assert (
            client.put(
                path + "/soap",
                headers=doctor,
                json={"soap": visit["soap"], "expected_version": visit["version"]},
            ).status_code
            == 409
        )
        passed(
            "persisted consultation journey remains signed, immutable and owner-only; existing visit/data retained"
        )
        return

    assert (
        client.post(
            endpoint + "/consultations/start",
            headers=doctor,
            json={"recording_consent": True},
        ).json()["id"]
        == visit["id"]
    )
    assert (
        client.post(
            path + "/sign",
            headers=doctor,
            json={"reviewed": True, "expected_version": visit["version"]},
        ).status_code
        == 409
    )
    assert client.get(path, headers=front).status_code == 403
    assert (
        client.get(path, headers=tokens["other-clinician@sahyog.demo"]).status_code
        == 403
    )
    no_audio = client.post(
        path + "/audio",
        headers=doctor | {"Content-Type": "audio/wav"},
        params={"expected_version": visit["version"]},
        content=b"not a wav",
    )
    assert no_audio.status_code == 422
    before = client.get("/patient/consultations", headers=patient).json()["items"]
    assert all(n["id"] != visit["id"] for n in before)
    # ASR success followed by SOAP failure retains its source without re-transcription.
    with transaction() as db:
        actual_actor = db.execute(
            "select * from care.actors where id='doctor-actor-003'"
        ).fetchone()
    wav_bytes = io.BytesIO()
    with wave.open(wav_bytes, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(b"\x00\x00" * 160)
    from fastapi import HTTPException

    preserved = "Subjective: Synthetic consultation recording checkpoint."
    with patch.object(gateway, "transcribe", return_value=preserved) as transcriber:
        with patch.object(
            consultations,
            "draft_workflow",
            side_effect=HTTPException(503, detail={"code": "AI_PROVIDER_UNAVAILABLE"}),
        ):
            try:
                consultations.audio(
                    actual_actor,
                    visit["id"],
                    wav_bytes.getvalue(),
                    "audio/wav",
                    visit["version"],
                )
            except HTTPException as err:
                assert err.status_code == 503
            else:
                raise AssertionError("Expected SOAP failure")
        visit = client.get(path, headers=doctor).json()
        assert (
            visit["transcript"] == preserved
            and visit["version"] == 2
            and visit["mode"] == "transcript_ready_for_review"
        )
        recovered = client.post(
            path + "/draft",
            headers=doctor,
            json={
                "transcript": visit["transcript"],
                "expected_version": visit["version"],
            },
        )
        assert recovered.status_code == 200 and transcriber.call_count == 1
        visit = recovered.json()
    source = "Subjective: Synthetic follow-up; the patient reports feeling tired.\nObjective: Blood pressure recorded at 120/80 mmHg.\nAssessment: The clinician stated that the recorded history needs review.\nPlan: Review the authored blood test at the next visit."
    response = client.post(
        path + "/draft",
        headers=doctor,
        json={"transcript": source, "expected_version": visit["version"]},
    )
    assert response.status_code == 200
    visit = response.json()
    assert (
        visit["state"] == "draft"
        and visit["mode"] == "manual_extractive_no_inference"
        and not visit["clinical_approved"]
    )
    assert "120/80" in visit["soap"]["objective"]
    assert (
        client.post(
            path + "/sign",
            headers=doctor,
            json={"reviewed": False, "expected_version": visit["version"]},
        ).status_code
        == 422
    )
    # Prescribing text in any edited section must not leak into the patient summary.
    clean_soap = visit["soap"].copy()
    private_soap = {
        k: "Take5mg of metformin; use one pill nightly." for k in visit["soap"]
    }
    response = client.put(
        path + "/soap",
        headers=doctor,
        json={"soap": private_soap, "expected_version": visit["version"]},
    )
    assert response.status_code == 200
    stale = visit["version"]
    visit = response.json()
    assert (
        client.post(
            path + "/sign",
            headers=doctor,
            json={"reviewed": True, "expected_version": stale},
        ).status_code
        == 409
    )
    restored = client.put(
        path + "/soap",
        headers=doctor,
        json={"soap": clean_soap, "expected_version": visit["version"]},
    )
    assert restored.status_code == 200
    visit = restored.json()
    response = client.post(
        path + "/sign",
        headers=doctor,
        json={"reviewed": True, "expected_version": visit["version"]},
    )
    assert response.status_code == 200
    signed = response.json()
    assert (
        signed["state"] == "signed"
        and signed["reviewed"]
        and signed["signature_kind"] == "simulated_clinician_attestation"
    )
    assert (
        client.put(
            path + "/soap",
            headers=doctor,
            json={"soap": private_soap, "expected_version": signed["version"]},
        ).status_code
        == 409
    )
    own = client.get("/patient/consultations", headers=patient)
    assert own.status_code == 200
    shared = next(n for n in own.json()["items"] if n["id"] == signed["id"])
    assert (
        shared["medication_instructions_withheld"] and not shared["clinical_approved"]
    )
    assert all(
        "5mg" not in value and "metformin" not in value and "pill" not in value
        for value in shared["soap"].values()
    )
    assert not {"transcript", "patient_id", "creator_actor_id"} & shared.keys()
    assert all(
        n["id"] != signed["id"]
        for n in client.get(
            "/patient/consultations", headers=tokens["other-patient@sahyog.demo"]
        ).json()["items"]
    )
    assert client.get("/patient/consultations", headers=front).status_code == 403
    assert client.get("/patient/consultations", headers=doctor).status_code == 403
    # The database enforces immutability as an additional server boundary.
    for query, args in [
        (
            "update care.consultations set transcript=%s where id=%s",
            ("changed", signed["id"]),
        ),
        (
            "update care.consultation_versions set hash=%s where consultation_id=%s",
            ("changed", signed["id"]),
        ),
    ]:
        blocked = False
        try:
            with transaction() as db:
                db.execute(query, args)
        except psycopg.Error:
            blocked = True
        assert blocked
    with transaction() as db:
        history = db.execute(
            "select payload,hash from care.consultation_versions where consultation_id=%s",
            (signed["id"],),
        ).fetchall()
        for item in history:
            assert (
                hashlib.sha256(
                    json.dumps(
                        item["payload"], sort_keys=True, separators=(",", ":")
                    ).encode()
                ).hexdigest()
                == item["hash"]
            )
        actor = db.execute(
            "select * from care.actors where id='doctor-actor-003'"
        ).fetchone()
        spent = db.execute(
            "select coalesce(sum(coalesce(actual_usd,reserved_usd)),0) as n from care.ai_attempts where created_at>=date_trunc('day',clock_timestamp() at time zone 'UTC') at time zone 'UTC'"
        ).fetchone()["n"]
    cfg = Settings(
        True,
        "unit-test-placeholder",
        "google/gemini-2.5-flash-lite",
        "google/gemini-2.5-flash-lite",
        spent + Decimal(".03"),
        Decimal(".03"),
        600,
        20971520,
    )

    def reserve():
        try:
            ident = gateway._reserve(
                actor, signed["id"], "consultation_soap", cfg.soap_model, 100
            )
            gateway._finish(ident, {"usage": {}})
            return "reserved"
        except Exception as err:
            from fastapi import HTTPException

            if isinstance(err, HTTPException) and err.status_code == 429:
                return "capped"
            raise

    with patch.object(gateway, "settings", lambda: cfg):
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: reserve(), range(2)))
    assert sorted(results) == ["capped", "reserved"]
    with transaction() as db:
        pending = db.execute(
            "select status,actual_usd,reserved_usd from care.ai_attempts where consultation_id=%s order by created_at desc limit 1",
            (signed["id"],),
        ).fetchone()
    assert (
        pending["status"] == "pending"
        and pending["actual_usd"] is None
        and pending["reserved_usd"] == Decimal(".03")
    )
    passed(
        "assigned doctor today/tomorrow/upcoming schedule, private patient history/prescriptions and consent-required consultation start"
    )
    passed(
        "LangGraph extractive no-key SOAP, mandatory server review, stale-version denial, immutable signed note and owner-only patient publication without medication instructions"
    )
    passed(
        "durable AI budget admission under concurrency; unknown costs remain pending reservations; no external model calls"
    )
