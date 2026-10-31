"""Real Auth/API checks for patient overview and appointment-scoped preparation."""

import hashlib, uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from api.app.db import transaction


def check_preparation(client, tokens, upload_id, passed):
    owner = tokens["patient@sahyog.demo"]
    doctor = tokens["clinician@sahyog.demo"]
    assert client.get("/patient/overview").status_code == 401
    for email in [
        "frontdesk@sahyog.demo",
        "caregiver@sahyog.demo",
        "clinician@sahyog.demo",
        "audit@sahyog.demo",
    ]:
        assert client.get("/patient/overview", headers=tokens[email]).status_code == 403
    slots = next(
        d["slots"]
        for d in client.get("/directory").json()["items"]
        if d["id"] == "doctor-003"
    )
    booking = client.post(
        "/bookings",
        headers=tokens["frontdesk@sahyog.demo"],
        json={
            "patient_id": "patient-001",
            "slot_id": slots[0]["id"],
            "idempotency_key": str(uuid.uuid4()),
            "front_desk_override": True,
        },
    )
    assert booking.status_code == 200
    id = booking.json()["id"]
    base = "/bookings/" + id
    overview = client.get("/patient/overview", headers=owner).json()
    with transaction() as db:
        expected = db.execute(
            """select a.id from care.appointments a join care.slots s on s.id=a.slot_id
            where a.patient_id='patient-001' and a.state='booked' and s.starts_at>clock_timestamp()
            order by s.starts_at,a.id limit 1"""
        ).fetchone()["id"]
    assert overview["appointment"]["id"] == expected
    assert overview["appointment"]["patient_name"] == "Arjun Rao"
    initial = client.get(base + "/preparation", headers=owner).json()
    assert (
        initial["version"] == 0 and initial["note"] == "" and initial["documents"] == []
    )
    note = "Questions to discuss at my next appointment. Synthetic test note."
    result = client.put(
        base + "/preparation", headers=owner, json={"note": note, "expected_version": 0}
    )
    assert result.status_code == 200 and result.json()["version"] == 1
    assert client.get(base + "/preparation", headers=owner).json()["note"] == note
    assert client.get(base + "/preparation", headers=doctor).json()["note"] == note
    assert (
        client.put(
            base + "/preparation",
            headers=owner,
            json={"note": "stale", "expected_version": 0},
        ).status_code
        == 409
    )
    assert (
        client.put(
            base + "/preparation",
            headers=owner,
            json={"note": "x" * 2001, "expected_version": 1},
        ).status_code
        == 422
    )

    def concurrent(_):
        return client.put(
            base + "/preparation",
            headers=owner,
            json={"note": note, "expected_version": 1},
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(concurrent, range(2)))
    assert sorted(r.status_code for r in results) == [200, 409]
    for email in [
        "other-patient@sahyog.demo",
        "frontdesk@sahyog.demo",
        "caregiver@sahyog.demo",
        "audit@sahyog.demo",
        "other-clinician@sahyog.demo",
    ]:
        headers = tokens[email]
        assert client.get(base + "/preparation", headers=headers).status_code == 403
        assert (
            client.put(
                base + "/preparation",
                headers=headers,
                json={"note": "forbidden", "expected_version": 2},
            ).status_code
            == 403
        )
        assert (
            client.post(
                base + "/documents", headers=headers, json={"document_id": upload_id}
            ).status_code
            == 403
        )
    assert (
        client.put(
            base + "/preparation",
            headers=doctor,
            json={"note": "forbidden", "expected_version": 2},
        ).status_code
        == 403
    )
    shared = client.post(
        base + "/documents", headers=owner, json={"document_id": upload_id}
    )
    assert shared.status_code == 200 and len(shared.json()["documents"]) == 1
    assert (
        len(
            client.post(
                base + "/documents", headers=owner, json={"document_id": upload_id}
            ).json()["documents"]
        )
        == 1
    )
    for headers in [owner, doctor]:
        pages = client.get(base + "/documents/" + upload_id + "/pages", headers=headers)
        assert pages.status_code == 200 and pages.json()["items"]
    assert (
        client.get("/documents/" + upload_id + "/pages", headers=doctor).status_code
        == 403
    )
    for email in [
        "other-patient@sahyog.demo",
        "frontdesk@sahyog.demo",
        "caregiver@sahyog.demo",
        "other-clinician@sahyog.demo",
    ]:
        assert (
            client.get(
                base + "/documents/" + upload_id + "/pages", headers=tokens[email]
            ).status_code
            == 403
        )
    raw = Path("/srv/data/synthetic/mvp1/v1.2/assets/prescription-102.pdf").read_bytes()
    foreign = client.post(
        "/uploads",
        headers=tokens["other-patient@sahyog.demo"],
        json={
            "patient_id": "patient-002",
            "mime": "application/pdf",
            "size_bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
        },
    ).json()["id"]
    assert (
        client.post(
            base + "/documents", headers=owner, json={"document_id": foreign}
        ).status_code
        == 403
    )
    assert (
        client.get(
            base + "/documents/" + foreign + "/pages", headers=doctor
        ).status_code
        == 404
    )
    # The linked scribe gets preparation separately; it never becomes transcript/order input.
    workspace = client.get("/encounters/encounter-001", headers=doctor).json()
    assert (
        workspace["preparation"]["appointment_id"]
        == workspace["encounter"]["appointment_id"]
    )
    with transaction() as db:
        original = db.execute(
            "select starts_at,ends_at from care.slots where id=%s",
            (booking.json()["slot_id"],),
        ).fetchone()
        db.execute(
            "update care.slots set starts_at=clock_timestamp()-interval '2 hours',ends_at=clock_timestamp()-interval '90 minutes' where id=%s",
            (booking.json()["slot_id"],),
        )
    try:
        assert (
            client.put(
                base + "/preparation",
                headers=owner,
                json={"note": note, "expected_version": 2},
            ).status_code
            == 409
        )
        assert (
            client.post(
                base + "/documents", headers=owner, json={"document_id": upload_id}
            ).status_code
            == 409
        )
    finally:
        with transaction() as db:
            db.execute(
                "update care.slots set starts_at=%s,ends_at=%s where id=%s",
                (original["starts_at"], original["ends_at"], booking.json()["slot_id"]),
            )
    with transaction() as db:
        for table in ["appointment_preparations", "appointment_documents"]:
            assert not db.execute(
                "select has_table_privilege(%s,%s,%s) as allowed",
                ("anon", "care." + table, "SELECT"),
            ).fetchone()["allowed"]
            assert not db.execute(
                "select has_table_privilege(%s,%s,%s) as allowed",
                ("authenticated", "care." + table, "SELECT"),
            ).fetchone()["allowed"]
            assert db.execute(
                "select relrowsecurity from pg_class where oid=%s::regclass",
                ("care." + table,),
            ).fetchone()["relrowsecurity"]
        assert (
            db.execute(
                "select note from care.appointment_preparations where appointment_id=%s",
                (id,),
            ).fetchone()["note"]
            == note
        )
        assert (
            db.execute(
                "select count(*) as n from care.audit where resource_id=%s and action='appointment_preparation_saved'",
                (id,),
            ).fetchone()["n"]
            == 2
        )
    passed(
        "patient next-appointment ordering includes reception bookings; durable notes, optimistic concurrency and finished-appointment boundaries"
    )
    passed(
        "appointment-only prescription sharing and idempotent attachment; assigned clinician reads, foreign/staff/caregiver denials and private RLS"
    )
