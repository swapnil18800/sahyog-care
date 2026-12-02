"""Doctor directory, live slots and appointment booking."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta

from ..actors import Actor
from ..db import connect, now_ist, rows, transaction
from .core import CareError, audit, patient_scope, require_role

SPECIALTIES = {
    "general_medicine": "General Medicine",
    "cardiology": "Cardiology",
    "endocrinology": "Endocrinology",
    "dermatology": "Dermatology",
}
CITIES = ("Pune", "Hyderabad")


def _norm_specialty(value: str | None) -> str | None:
    if not value:
        return None
    v = value.strip().lower().replace(" ", "_").replace("-", "_")
    aliases = {"cardiologist": "cardiology", "heart": "cardiology", "gp": "general_medicine",
               "general": "general_medicine", "physician": "general_medicine",
               "diabetes": "endocrinology", "thyroid": "endocrinology",
               "endocrinologist": "endocrinology", "skin": "dermatology",
               "dermatologist": "dermatology"}
    v = aliases.get(v, v)
    if v not in SPECIALTIES:
        raise CareError("UNKNOWN_SPECIALTY", f"Known specialties: {', '.join(SPECIALTIES)}.")
    return v


def search_doctors(actor: Actor, specialty: str | None = None, city: str | None = None) -> list[dict]:
    spec = _norm_specialty(specialty)
    sql, args = "select id, name, specialty, city, clinic from doctors where 1=1", []
    if spec:
        sql += " and specialty=?"
        args.append(spec)
    if city:
        sql += " and lower(city)=lower(?)"
        args.append(city.strip())
    with connect() as db:
        return rows(db.execute(sql + " order by city, name", args))


def list_slots(actor: Actor, doctor_id: str, days: int = 7) -> list[dict]:
    days = max(1, min(days, 7))
    start = now_ist() + timedelta(minutes=15)  # same 15-minute lead as Sahyog
    end = now_ist() + timedelta(days=days + 1)
    with connect() as db:
        if not db.execute("select 1 from doctors where id=?", (doctor_id,)).fetchone():
            raise CareError("UNKNOWN_DOCTOR", f"No doctor with id {doctor_id}.")
        found = rows(db.execute(
            "select id as slot_id, starts_at from slots where doctor_id=? and status='open' "
            "order by starts_at", (doctor_id,)))
    return [s for s in found if start <= datetime.fromisoformat(s["starts_at"]) <= end][:12]


def book_slot(actor: Actor, slot_id: str, patient_id: str | None = None) -> dict:
    require_role(actor, "patient", "frontdesk")
    pid = patient_scope(actor, patient_id)
    with transaction() as db:
        slot = db.execute("select * from slots where id=?", (slot_id,)).fetchone()
        if not slot:
            raise CareError("UNKNOWN_SLOT", f"No slot with id {slot_id}.")
        if datetime.fromisoformat(slot["starts_at"]) < now_ist() + timedelta(minutes=15):
            raise CareError("SLOT_STARTED", "That slot is too close to its start time.")
        claimed = db.execute(
            "update slots set status='booked' where id=? and status='open'", (slot_id,))
        if claimed.rowcount != 1:
            raise CareError("SLOT_TAKEN", "That slot has just been taken. Pick another.")
        appt_id = f"appt-{uuid.uuid4().hex[:8]}"
        db.execute(
            "insert into appointments values(?,?,?,?,?,?,?,?)",
            (appt_id, pid, slot["doctor_id"], slot_id, "confirmed", actor.id,
             now_ist().isoformat(), None))
        doctor = db.execute("select name, clinic from doctors where id=?",
                            (slot["doctor_id"],)).fetchone()
    audit(actor, "book_slot", appt_id, "ok")
    return {"appointment_id": appt_id, "status": "confirmed", "patient_id": pid,
            "doctor": doctor["name"], "clinic": doctor["clinic"], "starts_at": slot["starts_at"],
            "note": "Reminder delivery is simulated in this demo."}


def cancel_booking(actor: Actor, appointment_id: str) -> dict:
    require_role(actor, "patient", "frontdesk")
    with transaction() as db:
        appt = db.execute("select * from appointments where id=?", (appointment_id,)).fetchone()
        if not appt:
            raise CareError("UNKNOWN_APPOINTMENT", f"No appointment {appointment_id}.")
        patient_scope(actor, appt["patient_id"])
        if appt["status"] != "confirmed":
            raise CareError("NOT_CANCELLABLE", f"Appointment is {appt['status']}.")
        db.execute("update appointments set status='cancelled' where id=?", (appointment_id,))
        db.execute("update slots set status='open' where id=?", (appt["slot_id"],))
    audit(actor, "cancel_booking", appointment_id, "ok")
    return {"appointment_id": appointment_id, "status": "cancelled"}


def my_appointments(actor: Actor, patient_id: str | None = None) -> list[dict]:
    require_role(actor, "patient", "frontdesk")
    pid = patient_scope(actor, patient_id)
    with connect() as db:
        return rows(db.execute(
            "select a.id as appointment_id, a.status, s.starts_at, d.name as doctor, "
            "d.specialty, d.clinic from appointments a join slots s on s.id=a.slot_id "
            "join doctors d on d.id=a.doctor_id where a.patient_id=? order by s.starts_at",
            (pid,)))
