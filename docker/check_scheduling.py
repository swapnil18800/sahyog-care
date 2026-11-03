"""Real DB/API scheduling checks; temporary operational edits are restored."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
import uuid
from api.app.db import transaction


def check_scheduling(client, headers, passed):
    response = client.get("/directory")
    assert response.status_code == 200
    directory = response.json()
    now = datetime.fromisoformat(directory["server_now"])
    assert abs((datetime.now(timezone.utc) - now).total_seconds()) < 20
    slots = [s for d in directory["items"] for s in d["slots"]]
    assert slots and all(
        datetime.fromisoformat(s["starts_at"]) > now + timedelta(minutes=14)
        for s in slots
    )
    assert all(d["slots"] for d in directory["items"])
    expected = {
        "Endocrinology",
        "Cardiology",
        "Allergy and immunology",
        "Internal medicine",
    }
    assert {d["specialty"] for d in directory["items"]} == expected
    for specialty in expected:
        matching = client.get("/directory", params={"specialty": specialty}).json()[
            "items"
        ]
        assert len(matching) == 4 and all(d["specialty"] == specialty for d in matching)
        identifier = matching[0]["specialty_ids"][0]
        assert identifier != "specialty-001"
        assert {
            d["id"]
            for d in client.get("/directory", params={"specialty": identifier}).json()[
                "items"
            ]
        } == {d["id"] for d in matching}
    assert (
        client.get("/directory", params={"specialty": "unknown-specialty"}).json()[
            "items"
        ]
        == []
    )
    for condition in [
        "diabetes",
        "hypertension",
        "hypothyroidism",
        "allergic rhinitis",
    ]:
        assert client.get("/directory", params={"q": condition}).json()["items"]
    for city in ["Pune", "Hyderabad"]:
        local = client.get("/directory", params={"city": city}).json()
        assert local["total"] == 8 and len(local["items"]) == 8
        assert all(d["city"] == city and d["slots"] for d in local["items"])
        assert {d["specialty"] for d in local["items"]} == expected
        for specialty in expected:
            filtered = client.get(
                "/directory", params={"city": city, "specialty": specialty}
            ).json()
            assert filtered["total"] == 2 and len(filtered["items"]) == 2
            assert all(
                d["city"] == city and d["specialty"] == specialty
                for d in filtered["items"]
            )
    passed(
        "Pune and Hyderabad each have eight active bookable doctors, two per specialty; city/specialty filtering resolves"
    )
    # Setup upgrades old defaults but cannot overwrite an operator's specialty.
    import json
    from pathlib import Path
    from api.app.services.scheduling import seed_operational

    tables = json.loads(Path("api/seed.json").read_text())["tables"]
    with transaction() as db:
        with db.transaction(force_rollback=True):
            db.execute(
                "update care.doctors set specialty='General medicine',credential_label='General medicine' where id='doctor-001'"
            )
            db.execute(
                "update care.doctors set specialty='Operator specialty',credential_label='Operator focus' where id='doctor-008'"
            )
            seed_operational(db, tables)
            assert (
                db.execute(
                    "select specialty from care.doctors where id='doctor-001'"
                ).fetchone()["specialty"]
                == "Endocrinology"
            )
            assert db.execute(
                "select specialty,credential_label from care.doctors where id='doctor-008'"
            ).fetchone() == {
                "specialty": "Operator specialty",
                "credential_label": "Operator focus",
            }
    passed(
        "four relevant clinician specialties, correct name/ID filtering and condition search; generic-default upgrade preserves operator edits"
    )
    with transaction() as db:
        assert (
            db.execute("select count(*) as n from care.clinical_cases").fetchone()["n"]
            == 5
        )
        assert (
            db.execute("select count(*) as n from care.pharmacy_catalog").fetchone()[
                "n"
            ]
            == 4
        )
        assert (
            db.execute("select count(*) as n from care.medical_records").fetchone()["n"]
            == 30
        )
        assert (
            db.execute(
                "select count(*) as n from care.medical_records where source_version='mvp1.v1.3'"
            ).fetchone()["n"]
            == 24
        )
        assert not db.execute(
            "select has_function_privilege('anon','care.refresh_slots()','EXECUTE') as allowed"
        ).fetchone()["allowed"]
        original = db.execute(
            "select display_name from care.doctors where id='doctor-008'"
        ).fetchone()["display_name"]
        db.execute(
            "update care.doctors set display_name='Dr Sameer Kapoor' where id='doctor-008'"
        )
    try:
        assert (
            next(
                d
                for d in client.get("/directory").json()["items"]
                if d["id"] == "doctor-008"
            )["display_name"]
            == "Dr Sameer Kapoor"
        )
    finally:
        with transaction() as db:
            db.execute(
                "update care.doctors set display_name=%s where id='doctor-008'",
                (original,),
            )
    doctor_slot = next(s for s in slots if s["doctor_id"] == "doctor-008")
    body = {
        "patient_id": "patient-001",
        "slot_id": doctor_slot["id"],
        "idempotency_key": str(uuid.uuid4()),
    }
    with transaction() as db:
        schedules = db.execute(
            "select id,active from care.doctor_schedules where doctor_id='doctor-008'"
        ).fetchall()
        db.execute(
            "update care.doctor_schedules set active=false where doctor_id='doctor-008'"
        )
    try:
        assert client.post("/bookings", headers=headers, json=body).status_code == 409
        assert not next(
            d
            for d in client.get("/directory").json()["items"]
            if d["id"] == "doctor-008"
        )["slots"]
        assert client.post("/bookings", headers=headers, json=body).status_code == 409
    finally:
        with transaction() as db:
            for schedule in schedules:
                db.execute(
                    "update care.doctor_schedules set active=%s where id=%s",
                    (schedule["active"], schedule["id"]),
                )
            db.execute("select care.refresh_slots()")
    assert next(
        d for d in client.get("/directory").json()["items"] if d["id"] == "doctor-008"
    )["slots"]
    # Manual blocks survive automatic refresh and cannot be booked.
    with transaction() as db:
        db.execute(
            "update care.slots set status='blocked',block_reason='operator_test' where id=%s",
            (doctor_slot["id"],),
        )
    try:
        assert doctor_slot["id"] not in {
            s["id"]
            for d in client.get("/directory").json()["items"]
            for s in d["slots"]
        }
        assert client.post("/bookings", headers=headers, json=body).status_code == 409
    finally:
        with transaction() as db:
            db.execute(
                "update care.slots set status='available',block_reason=null where id=%s",
                (doctor_slot["id"],),
            )
    expired = "slot-clock-check-" + uuid.uuid4().hex
    with transaction() as db:
        db.execute(
            "insert into care.slots(id,doctor_id,clinic_id,starts_at,ends_at) values(%s,'doctor-001','clinic-001',clock_timestamp()-interval '2 hours',clock_timestamp()-interval '1 hour')",
            (expired,),
        )
    try:
        assert (
            client.post(
                "/bookings", headers=headers, json={**body, "slot_id": expired}
            ).status_code
            == 409
        )
    finally:
        with transaction() as db:
            db.execute("delete from care.slots where id=%s", (expired,))
    # Two distinct retry keys race for one currently available row: exactly one claim.
    latest = client.get("/directory").json()
    chosen = next(
        s for d in latest["items"] if d["id"] == "doctor-008" for s in d["slots"]
    )

    def claim(_):
        return client.post(
            "/bookings",
            headers=headers,
            json={
                **body,
                "slot_id": chosen["id"],
                "idempotency_key": str(uuid.uuid4()),
            },
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(claim, range(2)))
    assert sorted(r.status_code for r in results) == [200, 409]
    assert chosen["id"] not in {
        s["id"] for d in client.get("/directory").json()["items"] for s in d["slots"]
    }
    overlap = "slot-overlap-check-" + uuid.uuid4().hex
    with transaction() as db:
        db.execute(
            "insert into care.slots(id,doctor_id,clinic_id,starts_at,ends_at) values(%s,%s,%s,%s,%s)",
            (
                overlap,
                chosen["doctor_id"],
                chosen["clinic_id"],
                datetime.fromisoformat(chosen["starts_at"]) + timedelta(minutes=5),
                datetime.fromisoformat(chosen["ends_at"]) + timedelta(minutes=5),
            ),
        )
    try:
        assert (
            client.post(
                "/bookings",
                headers=headers,
                json={**body, "slot_id": overlap, "idempotency_key": str(uuid.uuid4())},
            ).status_code
            == 409
        )
        assert overlap not in {
            s["id"]
            for d in client.get("/directory").json()["items"]
            for s in d["slots"]
        }
    finally:
        with transaction() as db:
            db.execute("delete from care.slots where id=%s", (overlap,))
    case_doc = client.get("/documents/document-201/pages", headers=headers)
    assert case_doc.status_code == 200
    answer = client.post(
        "/questions",
        headers=headers,
        json={
            "document_id": "document-201",
            "question": "What status is recorded for the historical encounter?",
        },
    ).json()
    citation = answer["citations"][0]
    assert (
        case_doc.json()["items"][0]["text"][citation["start"] : citation["end"]]
        == answer["answer"]
        == citation["quote"]
    )
    passed(
        "live DB clock, future slots, relational directory edits, schedule changes/restoration and persistent manual blocks"
    )
    passed(
        "expired-slot rejection, concurrent unique slot claim, overlapping-time denial and booked-slot disappearance from the directory"
    )
    passed(
        "five cases across four conditions, four pharmacy entries and 30 patient records; new history citation resolves"
    )
