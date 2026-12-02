"""Patient documents with page-level citations, and appointment preparation notes.

Search returns cited excerpts, not answers: the agent may only restate what a
cited page says. Doctors see a patient's documents only when that patient has a
confirmed appointment with them. Front desk has no record access.
"""

from __future__ import annotations

import re
from datetime import datetime

from ..actors import Actor
from ..db import connect, now_ist, rows, transaction
from .core import CareError, audit, require_role

STOP = {"the", "a", "an", "my", "of", "in", "on", "what", "did", "does", "is", "was", "say",
        "about", "for", "to", "and", "me", "show", "tell", "last", "i", "do", "have", "how"}


def _readable_patient(actor: Actor, patient_id: str | None) -> str:
    require_role(actor, "patient", "doctor")
    if actor.role == "patient":
        if patient_id and patient_id != actor.patient_id:
            raise CareError("NOT_YOUR_RECORD", "Patients can only read their own records.")
        return actor.patient_id  # type: ignore[return-value]
    if not patient_id:
        raise CareError("PATIENT_REQUIRED", "Name the patient id (e.g. pat-001).")
    with connect() as db:
        linked = db.execute(
            "select 1 from appointments where patient_id=? and doctor_id=? and status='confirmed'",
            (patient_id, actor.doctor_id)).fetchone()
    if not linked:
        raise CareError("NO_CARE_RELATIONSHIP",
                        "Doctors can read records only for patients booked with them.")
    return patient_id


def list_documents(actor: Actor, patient_id: str | None = None) -> list[dict]:
    pid = _readable_patient(actor, patient_id)
    with connect() as db:
        docs = rows(db.execute(
            "select d.id as document_id, d.title, d.kind, d.issued_on, count(p.page) as pages "
            "from documents d left join pages p on p.document_id=d.id where d.patient_id=? "
            "group by d.id order by d.issued_on desc", (pid,)))
    audit(actor, "list_documents", pid, "ok")
    return docs


def _owned_document(actor: Actor, document_id: str):
    with connect() as db:
        doc = db.execute("select * from documents where id=?", (document_id,)).fetchone()
    if not doc:
        raise CareError("UNKNOWN_DOCUMENT", f"No document {document_id}.")
    _readable_patient(actor, doc["patient_id"])
    return doc


def get_page(actor: Actor, document_id: str, page: int = 1) -> dict:
    doc = _owned_document(actor, document_id)
    with connect() as db:
        row = db.execute("select text from pages where document_id=? and page=?",
                         (document_id, page)).fetchone()
    if not row:
        raise CareError("UNKNOWN_PAGE", f"{document_id} has no page {page}.")
    audit(actor, "get_page", f"{document_id}#{page}", "ok")
    return {"document_id": document_id, "title": doc["title"], "page": page, "text": row["text"]}


def _terms(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOP and len(t) > 1}


def search_records(actor: Actor, question: str, patient_id: str | None = None) -> dict:
    pid = _readable_patient(actor, patient_id)
    terms = _terms(question)
    with connect() as db:
        pages = rows(db.execute(
            "select p.document_id, d.title, p.page, p.text from pages p "
            "join documents d on d.id=p.document_id where d.patient_id=?", (pid,)))
    scored = []
    for p in pages:
        overlap = len(terms & _terms(p["text"] + " " + p["title"]))
        if overlap:
            scored.append((overlap, p))
    scored.sort(key=lambda x: -x[0])
    citations = [{"document_id": p["document_id"], "title": p["title"], "page": p["page"],
                  "quote": p["text"]} for _, p in scored[:3]]
    audit(actor, "search_records", pid, "hit" if citations else "no_match")
    return {
        "citations": citations,
        "instruction": "Answer only from these quotes and cite document_id and page. "
                       "If they do not answer the question, say so and suggest asking the doctor.",
    }


def save_prep_note(actor: Actor, appointment_id: str, note: str) -> dict:
    require_role(actor, "patient")
    note = note.strip()
    if not note or len(note) > 2000:
        raise CareError("INVALID_NOTE", "Note must be 1 to 2000 characters.")
    with transaction() as db:
        appt = db.execute(
            "select a.*, s.starts_at from appointments a join slots s on s.id=a.slot_id "
            "where a.id=?", (appointment_id,)).fetchone()
        if not appt or appt["patient_id"] != actor.patient_id:
            raise CareError("UNKNOWN_APPOINTMENT", "No such appointment for you.")
        if datetime.fromisoformat(appt["starts_at"]) <= now_ist():
            raise CareError("APPOINTMENT_STARTED", "Notes can only be saved before the visit.")
        db.execute("update appointments set prep_note=? where id=?", (note, appointment_id))
    audit(actor, "save_prep_note", appointment_id, "ok")
    return {"appointment_id": appointment_id, "saved": True,
            "visible_to": ["you", "your assigned doctor"]}
