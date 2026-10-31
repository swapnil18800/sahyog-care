"""Role-specific front-desk workflow through real Auth/API, without clinical access."""

import uuid
from datetime import datetime
from zoneinfo import ZoneInfo
from api.app.db import transaction


def check_reception(client, tokens, passed):
    path = "/front-desk/workspace"
    front = tokens["frontdesk@sahyog.demo"]
    patient = tokens["patient@sahyog.demo"]
    other = tokens["other-patient@sahyog.demo"]
    assert client.get(path).status_code == 401
    for email in [
        "patient@sahyog.demo",
        "other-patient@sahyog.demo",
        "caregiver@sahyog.demo",
        "clinician@sahyog.demo",
        "audit@sahyog.demo",
    ]:
        assert client.get(path, headers=tokens[email]).status_code == 403
    assert client.get(path + "?date=not-a-date", headers=front).status_code == 422
    response = client.get(path, headers=front)
    assert response.status_code == 200
    desk = response.json()
    assert {p["id"] for p in desk["patients"]} == {"patient-001"}
    assert desk["patients"][0]["display_name"] == "Arjun Rao"
    assert "patient-002" not in str(desk)
    profile = client.get("/me", headers=front).json()
    directory = client.get("/directory").json()
    available = [
        s
        for d in directory["items"]
        if d["id"] in {"doctor-005", "doctor-006", "doctor-007"}
        for s in d["slots"]
    ]
    assert len(available) > 3
    chosen = available[-1]
    key = "reception-" + uuid.uuid4().hex
    body = {
        "patient_id": "patient-001",
        "slot_id": chosen["id"],
        "idempotency_key": key,
        "front_desk_override": True,
    }
    assert (
        client.post(
            "/bookings", headers=front, json={**body, "patient_id": "patient-002"}
        ).status_code
        == 403
    )
    # Audit must derive from verified actor, even if a client omits the override flag.
    booked = client.post(
        "/bookings", headers=front, json={**body, "front_desk_override": False}
    )
    assert booked.status_code == 200
    appointment = booked.json()
    assert (
        client.post("/bookings", headers=front, json=body).json()["id"]
        == appointment["id"]
    )
    assert (
        client.post(
            "/bookings",
            headers=front,
            json={**body, "idempotency_key": str(uuid.uuid4())},
        ).status_code
        == 409
    )
    day = (
        datetime.fromisoformat(chosen["starts_at"])
        .astimezone(ZoneInfo("Asia/Kolkata"))
        .date()
        .isoformat()
    )
    dayboard = client.get(
        path + "?date=" + day + "&patient_id=patient-002", headers=front
    ).json()
    row = next(a for a in dayboard["appointments"] if a["id"] == appointment["id"])
    assert row["patient_name"] == "Arjun Rao" and row["booked_via"] == "Reception"
    assert set(row) == {
        "id",
        "patient_id",
        "patient_name",
        "doctor_name",
        "clinic_name",
        "starts_at",
        "ends_at",
        "state",
        "booked_via",
    }
    # Reception sees assigned patients' self-bookings too, without a global roster.
    directory = client.get("/directory").json()
    remaining = [
        s
        for d in directory["items"]
        for s in d["slots"]
        if datetime.fromisoformat(s["starts_at"])
        .astimezone(ZoneInfo("Asia/Kolkata"))
        .date()
        .isoformat()
        == day
    ]
    self_booking = client.post(
        "/bookings",
        headers=patient,
        json={
            "patient_id": "patient-001",
            "slot_id": remaining[0]["id"],
            "idempotency_key": str(uuid.uuid4()),
        },
    )
    assert self_booking.status_code == 200
    foreign = client.post(
        "/bookings",
        headers=other,
        json={
            "patient_id": "patient-002",
            "slot_id": remaining[1]["id"],
            "idempotency_key": str(uuid.uuid4()),
        },
    )
    assert foreign.status_code == 200
    roster = client.get(path + "?date=" + day, headers=front).json()
    ids = {a["id"] for a in roster["appointments"]}
    assert self_booking.json()["id"] in ids and foreign.json()["id"] not in ids
    assert all(a["patient_id"] == "patient-001" for a in roster["appointments"])
    for resource in [
        "/documents/document-101/pages",
        "/patients/patient-001/medication-plan",
        "/encounters/encounter-001",
        "/audit",
    ]:
        assert client.get(resource, headers=front).status_code == 403
    with transaction() as db:
        assert (
            db.execute(
                "select count(*) as n from care.audit where actor_id=%s and resource_id=%s and action='front_desk_booking'",
                (profile["id"], appointment["id"]),
            ).fetchone()["n"]
            == 1
        )
    passed(
        "reception-only roster, assigned-patient lookup and daily self/staff booking visibility; other roles and foreign patients denied"
    )
    passed(
        "assisted booking, same-key retry, claimed-slot rejection and actor-derived reception audit; clinical content remains inaccessible"
    )
