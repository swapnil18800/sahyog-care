"""HTTP checks for owned history and atomic booking lifecycle; synthetic rows only."""

import uuid
from concurrent.futures import ThreadPoolExecutor
from api.app.db import transaction


def check_patient_bookings(c, tokens, passed):
    patient = tokens["patient@sahyog.demo"]
    other = tokens["other-patient@sahyog.demo"]
    staff = tokens["frontdesk@sahyog.demo"]
    created = []

    def create(slot, headers=patient, pid="patient-001"):
        r = c.post(
            "/bookings",
            headers=headers,
            json={
                "patient_id": pid,
                "slot_id": slot,
                "idempotency_key": str(uuid.uuid4()),
            },
        )
        assert r.status_code == 200, "Lifecycle setup booking failed"
        row = r.json()
        created.append(row["id"])
        return row

    def change(row, action, headers=patient, **extra):
        body = {
            "expected_version": row["version"],
            "idempotency_key": str(uuid.uuid4()),
            **extra,
        }
        return (
            c.post(f'/bookings/{row["id"]}/{action}', headers=headers, json=body),
            body,
        )

    try:
        for city in ["Pune", "Hyderabad"]:
            r = c.get("/directory", params={"city": city})
            assert r.status_code == 200 and r.json()["items"]
            assert all(d["city"] == city for d in r.json()["items"])
        assert c.get("/patient/bookings").status_code == 401
        assert c.get("/patient/bookings", headers=staff).status_code == 403
        doctor = next(
            d for d in c.get("/directory").json()["items"] if d["id"] == "doctor-002"
        )
        slots = [s["id"] for s in doctor["slots"][:8]]
        assert len(slots) >= 6
        row = create(slots[0], staff)
        history = c.get("/patient/bookings", headers=patient).json()
        history = c.get("/patient/bookings?limit=50", headers=patient).json()
        assert any(r["id"] == row["id"] and r["can_manage"] for r in history["items"])
        assert not any(
            r["id"] == row["id"]
            for r in c.get("/patient/bookings", headers=other).json()["items"]
        )
        assert change(row, "cancel", other)[0].status_code == 403
        assert change(row, "cancel", staff)[0].status_code == 403
        assert change(row, "cancel", expected_version=999)[0].status_code == 409
        note = c.put(
            f'/bookings/{row["id"]}/preparation',
            headers=patient,
            json={"note": "Synthetic appointment preparation", "expected_version": 0},
        )
        assert note.status_code == 200
        taken = create(slots[1], other, "patient-002")
        assert change(row, "reschedule", slot_id=slots[1])[0].status_code == 409
        with transaction() as db:
            assert (
                db.execute(
                    "select slot_id from care.appointments where id=%s", (row["id"],)
                ).fetchone()["slot_id"]
                == slots[0]
            )
        changed, body = change(row, "reschedule", slot_id=slots[2])
        assert changed.status_code == 200
        assert (
            changed.json()["id"] == row["id"]
            and changed.json()["version"] == row["version"] + 1
        )
        assert (
            c.post(
                f'/bookings/{row["id"]}/reschedule', headers=patient, json=body
            ).json()
            == changed.json()
        )
        row = changed.json()
        replay = c.post(
            "/bookings",
            headers=staff,
            json={
                "patient_id": "patient-001",
                "slot_id": slots[0],
                "idempotency_key": row["idempotency_key"],
            },
        )
        assert replay.status_code == 200 and replay.json()["slot_id"] == slots[2]
        assert (
            c.get(f'/bookings/{row["id"]}/preparation', headers=patient).json()["note"]
            == "Synthetic appointment preparation"
        )
        reused = create(slots[0], other, "patient-002")
        # Concurrent stale-version submissions have exactly one winner.
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(
                pool.map(
                    lambda slot: change(row, "reschedule", slot_id=slot)[0], slots[3:5]
                )
            )
        assert sorted(r.status_code for r in results) == [200, 409]
        row = next(r.json() for r in results if r.status_code == 200)
        cancelled, body = change(row, "cancel")
        assert cancelled.status_code == 200 and cancelled.json()["state"] == "cancelled"
        assert (
            c.post(f'/bookings/{row["id"]}/cancel', headers=patient, json=body).json()
            == cancelled.json()
        )
        assert change(row, "reschedule", slot_id=slots[5])[0].status_code == 409
        released = create(row["slot_id"])
        assert any(
            r["id"] == row["id"]
            for r in c.get(
                "/patient/bookings?period=cancelled", headers=patient
            ).json()["items"]
        )
        assert not any(
            r["id"] == row["id"]
            for r in c.get("/patient/bookings", headers=patient).json()["items"]
        )
        # Model a past appointment independently of fixed demo clocks.
        with transaction() as db:
            old_id = "slot-" + uuid.uuid4().hex
            db.execute(
                "insert into care.slots(id,doctor_id,clinic_id,starts_at,ends_at,status) select %s,doctor_id,clinic_id,clock_timestamp()-interval '2 days',clock_timestamp()-interval '2 days'+interval '30 minutes','booked' from care.slots where id=%s",
                (old_id, slots[0]),
            )
            past_id = "appointment-" + str(uuid.uuid4())
            created.append(past_id)
            db.execute(
                "insert into care.appointments(id,actor_id,patient_id,slot_id,idempotency_key,encounter_id) values(%s,%s,'patient-001',%s,%s,%s)",
                (
                    past_id,
                    row["actor_id"],
                    old_id,
                    str(uuid.uuid4()),
                    "encounter-" + str(uuid.uuid4()),
                ),
            )
        offset, found = 0, False
        while True:
            past = c.get(
                "/patient/bookings",
                params={"period": "past", "limit": 50, "offset": offset},
                headers=patient,
            ).json()
            if any(r["id"] == past_id and not r["can_manage"] for r in past["items"]):
                found = True
                break
            if past["next_offset"] is None:
                break
            offset = past["next_offset"]
        assert found
        assert change({"id": past_id, "version": 1}, "cancel")[0].status_code == 409
        page = c.get("/patient/bookings?limit=1", headers=patient).json()
        assert len(page["items"]) == 1 and page["next_offset"] == 1
        assert "reminder_at" in page["items"][0]
        passed(
            "Pune/Hyderabad directory, reception-owned patient history, past/upcoming/cancelled pagination and mock reminder metadata"
        )
        passed(
            "owned cancel/reschedule, retry replay, stale versions, slot contention/reuse, concurrent changes and preparation retention"
        )
    finally:
        # Only rows created by this check; no operator bookings or clinical notes.
        with transaction() as db:
            db.execute(
                "delete from care.booking_changes where appointment_id=any(%s)",
                (created,),
            )
            db.execute(
                "delete from care.appointment_preparations where appointment_id=any(%s)",
                (created,),
            )
            freed = db.execute(
                "delete from care.appointments where id=any(%s) returning slot_id",
                (created,),
            ).fetchall()
            for slot in freed:
                db.execute(
                    "update care.slots set status='available' where id=%s",
                    (slot["slot_id"],),
                )
            if "old_id" in locals():
                db.execute("delete from care.slots where id=%s", (old_id,))
