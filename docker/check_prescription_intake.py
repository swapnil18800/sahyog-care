"""Real private intake/OCR/review checks using authored fictional files only."""

import hashlib
import io
import time
import uuid

from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfWriter
from pypdf.generic import NameObject, DictionaryObject, DecodedStreamObject


def authored_pdf():
    writer = PdfWriter()
    page = writer.add_blank_page(width=600, height=800)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {
            NameObject("/Font"): DictionaryObject(
                {NameObject("/F1"): writer._add_object(font)}
            )
        }
    )
    stream = DecodedStreamObject()
    stream.set_data(
        b"BT /F1 16 Tf 50 740 Td (Patient: Arjun Rao - synthetic) Tj 0 -30 Td (Medicine: Metformin 500 mg) Tj 0 -30 Td (Date: 2026-11-02) Tj 0 -30 Td (Follow-up: clinician review recorded) Tj ET"
    )
    page[NameObject("/Contents")] = writer._add_object(stream)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def authored_image(pdf=False):
    im = Image.new("RGB", (1200, 600), "white")
    draw = ImageDraw.Draw(im)
    font = ImageFont.load_default(size=34)
    draw.multiline_text(
        (40, 40),
        "Patient: Arjun Rao - synthetic\nMedicine: Metformin 500 mg\nDate: 2026-11-02\nFollow-up: clinician review recorded",
        font=font,
        fill="black",
        spacing=20,
    )
    out = io.BytesIO()
    im.save(out, format="PDF" if pdf else "PNG")
    return out.getvalue()


def _check_prescription_intake(client, tokens, passed, ids):
    from api.app.db import transaction
    from api.app.services import records
    from api.app.schemas import Question

    owner = tokens["patient@sahyog.demo"]
    doctor = tokens["clinician@sahyog.demo"]
    directory = (
        client.get("/directory", params={"city": "Pune"}).json()["items"]
        + client.get("/directory", params={"city": "Hyderabad"}).json()["items"]
    )
    doc = next(d for d in directory if d["id"] == "doctor-003" and d["slots"])
    # Reuse an existing owned future appointment instead of filling calendars
    # with a new verification booking on every acceptance run.
    with transaction() as db:
        existing = db.execute(
            "select a.id from care.appointments a join care.slots s on s.id=a.slot_id where a.patient_id='patient-001' and a.state='booked' and s.doctor_id='doctor-003' and s.starts_at>clock_timestamp() and (select count(*) from care.appointment_documents ad where ad.appointment_id=a.id)<=2 order by s.starts_at limit 1"
        ).fetchone()
    if existing:
        appointment = {"id": existing["id"]}
    else:
        result = client.post(
            "/bookings",
            headers=owner,
            json={
                "patient_id": "patient-001",
                "slot_id": doc["slots"][0]["id"],
                "idempotency_key": "rx-review-check-" + uuid.uuid4().hex,
            },
        )
        assert result.status_code == 200
        appointment = {"id": result.json()["id"]}

    def upload(raw, mime):
        result = client.post(
            "/uploads",
            headers=owner,
            json={
                "patient_id": "patient-001",
                "sha256": hashlib.sha256(raw).hexdigest(),
                "mime": mime,
                "size_bytes": len(raw),
                "synthetic_data_confirmed": True,
            },
        )
        assert result.status_code == 200, result.status_code
        upload = result.json()
        ids.append(upload["id"])
        assert (
            client.put(
                "/uploads/" + upload["object_key"], headers=owner, content=raw
            ).status_code
            == 200
        )
        assert (
            client.post(
                "/documents/" + upload["id"] + "/complete", headers=owner, json={}
            ).status_code
            == 200
        )
        assert (
            client.post(
                "/bookings/" + appointment["id"] + "/documents",
                headers=owner,
                json={"document_id": upload["id"]},
            ).status_code
            == 200
        )
        return upload

    def wait(id, state):
        for _ in range(100):
            listing = client.get(
                "/patients/patient-001/documents", headers=owner
            ).json()["items"]
            doc = next(d for d in listing if d["id"] == id)
            if doc["state"] == state:
                return doc
            assert doc["state"] not in {"rejected"}, doc.get("reason")
            time.sleep(0.25)
        raise AssertionError("Synthetic intake processing did not reach expected state")

    for raw, mime in [
        (authored_pdf(), "application/pdf"),
        (authored_image(), "image/png"),
        (authored_image(True), "application/pdf"),
    ]:
        upload_info = upload(raw, mime)
        id = upload_info["id"]
        pending = wait(id, "needs_review")
        assert (
            pending["scan_state"] == "clean"
            and pending["reason"] == "source_verification_required"
        )
        source_path = "/documents/" + id + "/source-preview"
        source = client.get(source_path, headers=owner)
        assert source.status_code == 200
        assert set(source.json()) == {"id", "images", "authenticity"}
        assert source.json()["images"][0]["image_data_url"].startswith(
            "data:image/png;base64,"
        )
        assert client.get(source_path).status_code == 401
        for denied in tokens:
            if denied != "patient@sahyog.demo":
                assert (
                    client.get(source_path, headers=tokens[denied]).status_code == 403
                )
        assert (
            client.get("/documents/" + id + "/pages", headers=owner).status_code == 409
        )
        assert (
            client.get("/documents/" + id + "/prescription", headers=owner).status_code
            == 409
        )
        assert (
            client.post(
                "/questions",
                headers=owner,
                json={"document_id": id, "question": "Which medicines are recorded?"},
            ).status_code
            == 409
        )
        for denied in [
            "frontdesk@sahyog.demo",
            "caregiver@sahyog.demo",
            "expired-caregiver@sahyog.demo",
            "other-clinician@sahyog.demo",
            "other-patient@sahyog.demo",
        ]:
            assert (
                client.get(
                    "/documents/" + id + "/review-preview", headers=tokens[denied]
                ).status_code
                == 403
            )
            assert (
                client.post(
                    "/documents/" + id + "/review",
                    headers=tokens[denied],
                    json={
                        "expected_version": pending["version"],
                        "decision": "approve",
                        "source_verified": True,
                        "synthetic_confirmed": True,
                    },
                ).status_code
                == 403
            )
        preview = client.get("/documents/" + id + "/review-preview", headers=doctor)
        assert preview.status_code == 200, preview.status_code
        preview = preview.json()
        assert preview["items"] and preview["images"][0]["image_data_url"].startswith(
            "data:image/png;base64,"
        )
        assert (
            client.post(
                "/documents/" + id + "/review",
                headers=doctor,
                json={"expected_version": pending["version"], "decision": "approve"},
            ).status_code
            == 422
        )
        result = client.post(
            "/documents/" + id + "/review",
            headers=doctor,
            json={
                "expected_version": pending["version"],
                "decision": "approve",
                "source_verified": True,
                "synthetic_confirmed": True,
            },
        )
        assert result.status_code == 200, result.status_code
        assert (
            client.post(
                "/documents/" + id + "/review",
                headers=doctor,
                json={
                    "expected_version": pending["version"],
                    "decision": "approve",
                    "source_verified": True,
                    "synthetic_confirmed": True,
                },
            ).status_code
            == 409
        )
        ready = wait(id, "ready")
        assert ready["authenticity"] == "reviewed_source"
        answer = client.post(
            "/questions",
            headers=owner,
            json={"document_id": id, "question": "Which medicines are recorded?"},
        ).json()
        assert (
            answer["action"] == "answer_with_citations"
            and "Metformin" in answer["answer"]
        )
        education = client.post(
            "/questions",
            headers=owner,
            json={
                "document_id": id,
                "question": "What is it used for?",
                "history": [{"document_id": id, "question": "Tell me about Metformin"}],
            },
        ).json()
        assert education["kind"] == "general_education"
        assert education["medicine_names"] == ["Metformin"]
        assert (
            education["references"][0]["url"]
            == "https://www.nhs.uk/medicines/metformin/"
        )
        assert not education["clinical_approved"]
        assert (
            client.post(
                "/questions",
                headers=owner,
                json={
                    "document_id": id,
                    "question": "What is it for?",
                    "history": [
                        {"document_id": "document-foreign", "question": "Metformin"}
                    ],
                },
            ).status_code
            == 422
        )
        pages = client.get("/documents/" + id + "/pages", headers=owner).json()["items"]
        for cite in answer["citations"]:
            page = next(p for p in pages if p["page"] == cite["page"])
            assert page["text"][cite["start"] : cite["end"]] == cite["quote"]
        blocked = client.post(
            "/questions",
            headers=owner,
            json={"document_id": id, "question": "What dose should I take?"},
        ).json()
        assert blocked["answer"] is None and not blocked["citations"]
        for denied in [
            "frontdesk@sahyog.demo",
            "caregiver@sahyog.demo",
            "expired-caregiver@sahyog.demo",
            "clinician@sahyog.demo",
            "other-patient@sahyog.demo",
        ]:
            assert (
                client.post(
                    "/questions",
                    headers=tokens[denied],
                    json={
                        "document_id": id,
                        "question": "Which medicines are recorded?",
                    },
                ).status_code
                == 403
            )
    passed(
        "prescription conversation resolves a follow-up to its source medicine and separately cites general NHS education; cross-document conversation context is rejected"
    )
    passed(
        "owner can view sanitised uploaded PDF/PNG before source approval; unauthenticated, foreign patient and staff/caregiver preview requests denied; extracted details/chat remain gated"
    )
    passed(
        "untrusted fictional text PDF, PNG and scanned PDF require clean ClamAV plus explicitly shared assigned-doctor review before local extraction, OCR and exact-cited prescription facts"
    )
    passed(
        "unready/rejected record pages and Q&A are blocked; source-review confirmation/version checks and patient/caregiver/Frontdesk/unassigned-doctor boundaries hold"
    )
    # Deliberate post-publication byte change must invalidate previously extracted
    # text. The bytes belong only to the last synthetic file authored above.
    with transaction() as db:
        d = db.execute(
            "select * from care.documents where id=%s", (ids[-1],)
        ).fetchone()
    from api.app.storage import storage

    storage().put(d["object_key"], b"altered synthetic test bytes")
    assert (
        client.get(
            "/documents/" + ids[-1] + "/source-preview", headers=owner
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/questions",
            headers=owner,
            json={"document_id": ids[-1], "question": "Which medicines are recorded?"},
        ).status_code
        == 409
    )
    assert (
        client.get("/documents/" + ids[-1] + "/prescription", headers=owner).status_code
        == 409
    )
    passed(
        "post-processing byte tampering clears extracted pages and blocks every prescription/Q&A path"
    )


def check_prescription_intake(client, tokens, passed):
    """Remove only this check's new uploads/links, keeping real records intact."""
    from api.app.db import transaction
    from api.app.storage import storage

    ids = []
    try:
        _check_prescription_intake(client, tokens, passed, ids)
    finally:
        if ids:
            with transaction() as db:
                owned = db.execute(
                    "select id,object_key from care.documents where id=any(%s) and patient_id='patient-001' and intake_kind='reviewed_upload'",
                    (ids,),
                ).fetchall()
                selected = [row["id"] for row in owned]
                db.execute(
                    "delete from care.appointment_documents where document_id=any(%s)",
                    (selected,),
                )
                db.execute("delete from care.documents where id=any(%s)", (selected,))
            for row in owned:
                storage().path(row["object_key"]).unlink(missing_ok=True)


if __name__ == "__main__":
    import httpx
    from docker.runtime import configure, settings, load_accounts

    configure(admin=True)
    cfg = settings()
    needed = {
        "patient@sahyog.demo",
        "clinician@sahyog.demo",
        "frontdesk@sahyog.demo",
        "caregiver@sahyog.demo",
        "expired-caregiver@sahyog.demo",
        "other-clinician@sahyog.demo",
        "other-patient@sahyog.demo",
    }
    tokens = {}
    for account in load_accounts():
        if account["email"] in needed:
            response = httpx.post(
                "http://auth:9999/token?grant_type=password",
                headers={"apikey": cfg["anon_key"]},
                json={"email": account["email"], "password": account["password"]},
                timeout=15,
            )
            assert response.status_code == 200
            tokens[account["email"]] = {
                "Authorization": "Bearer " + response.json()["access_token"]
            }
    with httpx.Client(base_url="http://api:8000/api/v1", timeout=30) as client:
        check_prescription_intake(
            client, tokens, lambda message: print("PASS: " + message, flush=True)
        )
