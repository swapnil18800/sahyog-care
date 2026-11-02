"""Real HTTP role dashboards, identities and three complete synthetic patient views."""

from api.app.db import transaction


def check_dashboards(client, tokens, passed):
    assert client.get("/patient/dashboard").status_code == 401
    for email in [
        "clinician@sahyog.demo",
        "frontdesk@sahyog.demo",
        "caregiver@sahyog.demo",
        "audit@sahyog.demo",
    ]:
        assert (
            client.get("/patient/dashboard", headers=tokens[email]).status_code == 403
        )
    for email, name, count, records in [
        ("patient@sahyog.demo", "Arjun Rao", 2, 14),
        ("other-patient@sahyog.demo", "Kavya Menon", 2, 14),
        ("riya@sahyog.demo", "Riya Sharma", 1, 2),
    ]:
        headers = tokens[email]
        me = client.get("/me", headers=headers).json()
        assert (
            me["display_name"] == name
            and me["role_label"] == "Patient"
            and me["username"] == email.split("@")[0]
        )
        response = client.get("/patient/dashboard", headers=headers)
        assert response.status_code == 200
        data = response.json()
        assert data["display_name"] == name and len(data["conditions"]) == count
        assert (
            data["record_count"] >= records
            and data["past_count"] >= 3
            and data["upcoming_count"] >= 0
        )
        for period, field in [
            ("upcoming", "upcoming_count"),
            ("past", "past_count"),
            ("cancelled", "cancelled_count"),
        ]:
            history = client.get(
                "/patient/bookings", headers=headers, params={"period": period}
            ).json()
            assert data[field] == history["total"]
        assert data["doctors"] and all(d["past_bookings"] > 0 for d in data["doctors"])
        assert all(
            not c["clinical_approved"]
            and c["source_url"].startswith("https://www.nhs.uk/")
            for c in data["conditions"]
        )
        assert client.get("/staff/dashboard", headers=headers).status_code == 403
    assert (
        client.get(
            "/documents/document-301/pages", headers=tokens["patient@sahyog.demo"]
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/documents/document-101/pages", headers=tokens["riya@sahyog.demo"]
        ).status_code
        == 403
    )
    own = client.get(
        "/documents/document-301/pages", headers=tokens["riya@sahyog.demo"]
    )
    assert own.status_code == 200 and own.json()["items"]
    answer = client.post(
        "/questions",
        headers=tokens["riya@sahyog.demo"],
        json={
            "document_id": "document-301",
            "question": "What status is recorded for the historical encounter?",
        },
    ).json()
    citation = answer["citations"][0]
    text = own.json()["items"][0]["text"]
    assert text[citation["start"] : citation["end"]] == answer["answer"]
    for email, label in [
        ("clinician@sahyog.demo", "Doctor"),
        ("frontdesk@sahyog.demo", "Frontdesk"),
    ]:
        headers = tokens[email]
        me = client.get("/me", headers=headers).json()
        assert me["role_label"] == label and me["display_name"] and me["username"]
        response = client.get("/staff/dashboard", headers=headers)
        assert response.status_code == 200
        data = response.json()
        assert (
            len(data["stats"]) == 3
            and not {"conditions", "documents", "medicines", "note"} & data.keys()
        )
        with transaction() as db:
            for visit in data["appointments"]:
                if label == "Doctor":
                    assert db.execute(
                        "select 1 from care.appointments a join care.slots s on s.id=a.slot_id where a.id=%s and s.doctor_id='doctor-003'",
                        (visit["id"],),
                    ).fetchone()
                else:
                    assert visit["patient_id"] == "patient-001"
    passed(
        "three named patient dashboards, source-linked general education, past/future bookings, familiar doctors and private records/citations"
    )
    passed(
        "provider-derived usernames and Patient/Doctor/Frontdesk labels; assigned doctor schedule and administrative-only frontdesk dashboard with cross-role denials"
    )
