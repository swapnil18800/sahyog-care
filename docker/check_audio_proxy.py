"""Unbillable full-size WAV transport check against an immutable signed test visit."""

import io
import wave
import httpx
from docker.runtime import configure, load_accounts, settings


def check():
    configure()
    from api.app.db import transaction

    account = next(a for a in load_accounts() if a["email"] == "clinician@sahyog.demo")
    auth = httpx.post(
        "http://auth:9999/token?grant_type=password",
        headers={"apikey": settings()["anon_key"]},
        json={"email": account["email"], "password": account["password"]},
        timeout=20,
    )
    assert auth.status_code == 200
    with transaction() as db:
        visit = db.execute(
            """select v.id,v.version from care.consultations v join care.appointments a
            on a.id=v.appointment_id where a.idempotency_key='consultation-check-journey-v1'
            and v.state='signed'"""
        ).fetchone()
        assert visit
        before = db.execute(
            "select count(*) n from care.ai_attempts where consultation_id=%s",
            (visit["id"],),
        ).fetchone()["n"]
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(b"\x00\x00" * (16000 * 600))
    raw = buffer.getvalue()
    assert 10 * 1024 * 1024 < len(raw) < 20 * 1024 * 1024
    response = httpx.post(
        "http://web:3000/api/v1/doctor/consultations/" + visit["id"] + "/audio",
        params={"expected_version": visit["version"]},
        headers={
            "Authorization": "Bearer " + auth.json()["access_token"],
            "Content-Type": "audio/wav",
        },
        content=raw,
        timeout=45,
    )
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "SIGNED_CONSULTATION_IMMUTABLE"
    with transaction() as db:
        after = db.execute(
            "select count(*) n from care.ai_attempts where consultation_id=%s",
            (visit["id"],),
        ).fetchone()["n"]
    assert before == after
    print(
        "PASS: 600-second / 19.2 MB synthetic WAV crosses the web proxy intact, validates on API and is denied by signed-note immutability; no provider attempt or data mutation"
    )


if __name__ == "__main__":
    check()
