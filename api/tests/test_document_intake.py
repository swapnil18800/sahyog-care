"""Synthetic document structure and publication gates, never authenticity claims."""

import hashlib
import io
from contextlib import contextmanager
from unittest.mock import Mock

import pytest
from fastapi import HTTPException
from pypdf import PdfWriter
from pypdf.generic import NameObject, TextStringObject
from api.app.services import document_intake as intake, records


def blank_pdf():
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def test_integrity_rejects_changed_bytes_and_sizes():
    raw = b"fictional"
    intake.integrity(raw, hashlib.sha256(raw).hexdigest(), len(raw))
    for digest, size in [("0" * 64, len(raw)), (hashlib.sha256(raw).hexdigest(), 1)]:
        with pytest.raises(intake.IntakeError):
            intake.integrity(raw, digest, size)


def test_pdf_active_content_encryption_revisions_and_polyglots_block():
    raw = blank_pdf()
    intake.structure(raw, "application/pdf")
    with pytest.raises(intake.IntakeError):
        intake.structure(raw + b"<script>fictional</script>", "application/pdf")
    with pytest.raises(intake.IntakeError):
        intake.structure(raw + b"\n%%EOF", "application/pdf")
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.add_js("app.alert('synthetic')")
    out = io.BytesIO()
    writer.write(out)
    with pytest.raises(intake.IntakeError, match="active_pdf_content"):
        intake.structure(out.getvalue(), "application/pdf")
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.encrypt("fictional")
    out = io.BytesIO()
    writer.write(out)
    with pytest.raises(intake.IntakeError, match="encrypted_pdf"):
        intake.structure(out.getvalue(), "application/pdf")


def test_image_type_trailing_bytes_and_pixel_bombs_block():
    from PIL import Image

    out = io.BytesIO()
    Image.new("RGB", (20, 20), "white").save(out, format="PNG")
    raw = out.getvalue()
    intake.structure(raw, "image/png")
    for data, mime in [(raw, "image/jpeg"), (raw + b"ZIP", "image/png")]:
        with pytest.raises(intake.IntakeError):
            intake.structure(data, mime)
    out = io.BytesIO()
    Image.new("1", (4000, 4000)).save(out, format="PNG")
    with pytest.raises(intake.IntakeError, match="pixel_limit"):
        intake.structure(out.getvalue(), "image/png")


def test_scan_unavailable_is_never_clean(monkeypatch):
    monkeypatch.setattr(intake.socket, "create_connection", Mock(side_effect=OSError()))
    assert intake.scan(b"fictional") == "unavailable"


def test_factual_questions_quote_exact_owned_lines_without_medical_advice():
    text = "Patient: Fictional Person\nDate: 2026-11-02\nMedicine: Example tablet 5 mg\nFollow-up: clinician review recorded\nSource encounter status: finished"
    pages = [{"page": 1, "text": text}]
    for question, expected in [
        ("Which medicines are recorded?", "Medicine: Example tablet 5 mg"),
        ("What date is recorded?", "Date: 2026-11-02"),
        ("What follow-up is recorded?", "Follow-up: clinician review recorded"),
        (
            "What status is recorded for the historical encounter?",
            "Source encounter status: finished",
        ),
    ]:
        answer = intake.factual_answer("upload-fictional", question, pages)
        assert (
            answer["action"] == "answer_with_citations" and answer["answer"] == expected
        )
        citation = answer["citations"][0]
        assert (
            text[citation["start"] : citation["end"]] == citation["quote"] == expected
        )
    for question in [
        "Should I take the medicine?",
        "What dose should I use?",
        "Can I stop it?",
        "What does this treat?",
    ]:
        result = intake.factual_answer("upload-fictional", question, pages)
        assert result["action"] == "clinician_handoff" and result["answer"] is None
    assert (
        intake.factual_answer("upload-fictional", "What is tomorrow's weather?", pages)[
            "action"
        ]
        == "insufficient_evidence"
    )


@pytest.mark.parametrize(
    "state", ["received", "validating", "processing", "needs_review", "rejected"]
)
def test_unready_document_never_releases_pages_or_prescription(monkeypatch, state):
    doc = {
        "id": "upload-test",
        "object_key": "private/test",
        "state": state,
        "patient_id": "patient-001",
        "sha256": "1" * 64,
    }
    monkeypatch.setattr(records, "document", lambda *a: doc)
    monkeypatch.setattr(records, "fixtures", lambda *a: [])
    for operation in [records.pages, records.prescription]:
        with pytest.raises(HTTPException) as error:
            operation({}, "upload-test")
        assert error.value.status_code == 409


@pytest.mark.parametrize(
    "change",
    [
        {"review_state": "pending"},
        {"scan_state": "unavailable"},
        {"integrity_state": "failed"},
        {"source_verified": False},
    ],
)
def test_ready_state_alone_cannot_bypass_upload_review(change):
    doc = {
        "state": "ready",
        "intake_kind": "reviewed_upload",
        "integrity_state": "verified",
        "scan_state": "clean",
        "review_state": "approved",
        "source_verified": True,
    } | change
    with pytest.raises(HTTPException):
        records.require_ready(doc)


def test_owner_can_preview_safe_unapproved_file_without_releasing_extraction(
    monkeypatch,
):
    from api.app.services import access

    monkeypatch.setattr(access, "audit", lambda *a: None)
    raw = blank_pdf()
    doc = {
        "id": "upload-test",
        "patient_id": "patient-001",
        "object_key": "private/test",
        "state": "needs_review",
        "integrity_state": "verified",
        "scan_state": "clean",
        "review_state": "pending",
        "source_verified": False,
        "intake_kind": "reviewed_upload",
        "mime": "application/pdf",
        "sha256": hashlib.sha256(raw).hexdigest(),
        "size_bytes": len(raw),
    }
    monkeypatch.setattr(records, "document", lambda *a: doc)
    monkeypatch.setattr(
        records, "storage", lambda: type("Storage", (), {"get": lambda *a: raw})()
    )
    monkeypatch.setattr(records, "audit", lambda *a: None)
    renderer = Mock(
        return_value=[{"page": 1, "image_data_url": "data:image/png;base64,test"}]
    )
    monkeypatch.setattr(intake, "preview_images", renderer)
    extractor = Mock(side_effect=AssertionError("Preview must not run OCR"))
    monkeypatch.setattr(intake, "extracted_pages", extractor)
    owner = {"id": "patient-actor", "role": "patient", "patient_ids": ["patient-001"]}
    assert records.source_preview(owner, doc["id"])["images"][0]["page"] == 1
    extractor.assert_not_called()
    with pytest.raises(HTTPException):
        records.require_ready(doc)
    for actor in [
        owner | {"patient_ids": ["patient-002"]},
        owner | {"role": "caregiver"},
        owner | {"role": "doctor"},
        owner | {"role": "front_desk"},
    ]:
        with pytest.raises(HTTPException) as exc:
            records.source_preview(actor, doc["id"])
        assert exc.value.status_code == 403
    for change in [
        {"scan_state": "unavailable"},
        {"scan_state": "blocked"},
        {"integrity_state": "failed"},
        {"state": "processing"},
        {"review_state": "rejected"},
    ]:
        previous = doc.copy()
        doc.update(change)
        with pytest.raises(HTTPException):
            records.source_preview(owner, doc["id"])
        doc.update(previous)
    renderer.assert_called_once()
    doc["sha256"] = "0" * 64
    with pytest.raises(HTTPException):
        records.source_preview(owner, doc["id"])
    renderer.assert_called_once()


def test_ownership_and_readiness_precede_guardrail_or_answer(monkeypatch):
    from api.app.services import guardrails

    checker = Mock()
    monkeypatch.setattr(guardrails, "check", checker)

    def denied(*args):
        raise HTTPException(403)

    monkeypatch.setattr(records, "pages", denied)
    with pytest.raises(HTTPException):
        records.answer(
            {},
            type("Question", (), {"document_id": "foreign", "question": "Explain"})(),
        )
    checker.assert_not_called()
