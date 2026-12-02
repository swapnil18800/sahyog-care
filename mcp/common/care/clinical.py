"""Doctor-only tools: schedule, encounters, SOAP drafts and medication preview.

Drafts are transcript-grounded and extractive, as in Sahyog's no-key path: every
line comes verbatim from the transcript. Nothing here signs a note, approves a
plan or releases medication instructions to a patient.
"""

from __future__ import annotations

from ..actors import Actor
from ..db import connect, rows
from .core import CareError, audit, require_role

SOAP_LABELS = {
    "subjective": "subjective",
    "objective": "objective",
    "assessment": "assessment_as_stated",
    "plan": "plan_as_stated",
}


def upcoming_schedule(actor: Actor) -> list[dict]:
    require_role(actor, "doctor")
    with connect() as db:
        result = rows(db.execute(
            "select a.id as appointment_id, e.id as encounter_id, s.starts_at, p.id as patient_id, "
            "p.name as patient, a.prep_note is not null as has_prep_note from appointments a "
            "join slots s on s.id=a.slot_id join patients p on p.id=a.patient_id "
            "left join encounters e on e.appointment_id=a.id "
            "where a.doctor_id=? and a.status='confirmed' order by s.starts_at",
            (actor.doctor_id,)))
    audit(actor, "upcoming_schedule", actor.doctor_id or "", "ok")
    return result


def _encounter(actor: Actor, encounter_id: str):
    require_role(actor, "doctor")
    with connect() as db:
        enc = db.execute("select * from encounters where id=?", (encounter_id,)).fetchone()
    if not enc:
        raise CareError("UNKNOWN_ENCOUNTER", f"No encounter {encounter_id}.")
    if enc["doctor_id"] != actor.doctor_id:
        raise CareError("NOT_ASSIGNED", "This encounter is assigned to another doctor.")
    return enc


def get_encounter(actor: Actor, encounter_id: str) -> dict:
    enc = _encounter(actor, encounter_id)
    with connect() as db:
        prep = db.execute("select prep_note from appointments where id=?",
                          (enc["appointment_id"],)).fetchone()
    audit(actor, "get_encounter", encounter_id, "ok")
    return {"encounter_id": encounter_id, "patient_id": enc["patient_id"],
            "transcript": enc["transcript"], "patient_prep_note": prep["prep_note"]}


def draft_soap(actor: Actor, encounter_id: str) -> dict:
    enc = _encounter(actor, encounter_id)
    sections: dict[str, list[str]] = {v: [] for v in SOAP_LABELS.values()}
    for line in enc["transcript"].splitlines():
        prefix, sep, text = line.partition(":")
        key = SOAP_LABELS.get(prefix.strip().lower()) if sep else None
        (sections[key] if key else sections["subjective"]).append((text if key else line).strip())
    draft = {k: "\n".join(v) if v else "Not discussed." for k, v in sections.items()}
    audit(actor, "draft_soap", encounter_id, "ok")
    return {"encounter_id": encounter_id, "status": "draft", "clinical_approved": False,
            "mode": "extractive_from_transcript", "soap": draft,
            "note": "Every line is quoted from the transcript. The doctor must review and sign."}


def medication_preview(actor: Actor, encounter_id: str) -> dict:
    enc = _encounter(actor, encounter_id)
    with connect() as db:
        rx = rows(db.execute(
            "select d.id as document_id, p.page, p.text from documents d join pages p "
            "on p.document_id=d.id where d.patient_id=? and d.kind='prescription'",
            (enc["patient_id"],)))
    mentioned = [l.split(":", 1)[1].strip() for l in enc["transcript"].splitlines()
                 if l.lower().startswith("plan:") and "mg" in l.lower()]
    audit(actor, "medication_preview", encounter_id, "ok")
    return {"encounter_id": encounter_id, "patient_visible": False,
            "on_file_prescriptions": rx, "mentioned_in_consultation": mentioned,
            "note": "Sources for the doctor to reconcile. This is not an order."}
