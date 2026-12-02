"""Authorization lives in the services, so every client and server inherits it."""

import pytest

from common.actors import DEMO_ACTORS
from common.care import booking, clinical, records
from common.care.core import CareError
from common.db import TRANSCRIPT_ENC_001, connect

arjun, kavya = DEMO_ACTORS["demo-arjun"], DEMO_ACTORS["demo-kavya"]
meera, ananya = DEMO_ACTORS["demo-dr-meera"], DEMO_ACTORS["demo-dr-ananya"]
desk = DEMO_ACTORS["demo-frontdesk"]


def code(fn, *args):
    with pytest.raises(CareError) as exc:
        fn(*args)
    return exc.value.code


def test_specialty_synonyms():
    assert [d["name"] for d in booking.search_doctors(arjun, "heart", "pune")] == ["Dr. Rahul Desai"]


def test_patient_cannot_book_for_someone_else():
    assert code(booking.book_slot, arjun, "slot-002-3-10", "pat-002") == "NOT_YOUR_RECORD"


def test_doctor_cannot_book_and_desk_only_for_assigned():
    assert code(booking.book_slot, meera, "slot-002-3-10") == "FORBIDDEN_ROLE"
    assert code(booking.book_slot, desk, "slot-002-3-10", "pat-003") == "NOT_ASSIGNED"


def test_double_booking_is_refused_and_cancel_releases():
    first = booking.book_slot(kavya, "slot-002-4-12")
    assert code(booking.book_slot, arjun, "slot-002-4-12") == "SLOT_TAKEN"
    booking.cancel_booking(kavya, first["appointment_id"])
    assert any(s["slot_id"] == "slot-002-4-12" for s in booking.list_slots(arjun, "doc-002"))


def test_records_scope():
    assert {d["document_id"] for d in records.list_documents(arjun)} == {"docu-101", "docu-102"}
    assert code(records.list_documents, kavya, "pat-001") == "NOT_YOUR_RECORD"
    assert code(records.get_page, kavya, "docu-101", 1) == "NOT_YOUR_RECORD"
    assert records.list_documents(meera, "pat-001")  # booked with Dr. Meera
    assert code(records.list_documents, ananya, "pat-001") == "NO_CARE_RELATIONSHIP"
    assert code(records.list_documents, desk, "pat-001") == "FORBIDDEN_ROLE"


def test_search_returns_citations_not_answers():
    hit = records.search_records(arjun, "What was my HbA1c?")["citations"][0]
    assert (hit["document_id"], hit["page"]) == ("docu-101", 2) and "7.4" in hit["quote"]


def test_soap_draft_is_extractive_and_unsigned():
    draft = clinical.draft_soap(meera, "enc-001")
    assert draft["clinical_approved"] is False and draft["status"] == "draft"
    for section in draft["soap"].values():
        for line in section.splitlines():
            assert line == "Not discussed." or line in TRANSCRIPT_ENC_001
    assert code(clinical.draft_soap, ananya, "enc-001") == "NOT_ASSIGNED"
    assert code(clinical.draft_soap, arjun, "enc-001") == "FORBIDDEN_ROLE"


def test_medication_preview_is_never_patient_visible():
    assert clinical.medication_preview(meera, "enc-001")["patient_visible"] is False


def test_audit_has_no_record_text():
    records.search_records(arjun, "metformin dose and HbA1c")
    with connect() as db:
        dump = " ".join(" ".join(map(str, r)) for r in db.execute("select * from audit"))
    assert "HbA1c" not in dump and "metformin" not in dump.lower()
