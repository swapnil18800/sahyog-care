"""Owned appointment preparation; no diagnosis, clinical-note or order writes."""

from ..db import transaction
from ..errors import deny
from .core import audit
from .patients import for_actor


def _appointment(db, actor, id, write=False):
    # Serialize preparation writes without granting UPDATE on booked appointments.
    if write:
        db.execute(
            "select pg_advisory_xact_lock(hashtextextended(%s,0))",
            ("preparation:" + id,),
        )
    row = db.execute(
        """select a.id,a.patient_id,a.encounter_id,s.doctor_id,
        s.ends_at>clock_timestamp() and a.state='booked' as editable
        from care.appointments a join care.slots s on s.id=a.slot_id
        where a.id=%s""",
        (id,),
    ).fetchone()
    if not row:
        deny("NOT_FOUND", 404)
    owner = actor["role"] == "patient" and row["patient_id"] in actor["patient_ids"]
    clinician = actor["role"] == "doctor" and actor.get("doctor_id") == row["doctor_id"]
    if not owner and not (clinician and not write):
        deny("ACCESS_DENIED")
    if write and not row["editable"]:
        deny("APPOINTMENT_FINISHED", 409)
    return row


def _read(db, id):
    row = db.execute(
        "select note,version,updated_at from care.appointment_preparations where appointment_id=%s",
        (id,),
    ).fetchone()
    docs = db.execute(
        """select d.id,d.state,jsonb_array_length(d.pages) as page_count,ad.added_at
        from care.appointment_documents ad join care.documents d on d.id=ad.document_id
        where ad.appointment_id=%s order by ad.added_at,d.id""",
        (id,),
    ).fetchall()
    return {
        "appointment_id": id,
        **(row or {"note": "", "version": 0, "updated_at": None}),
        "documents": docs,
    }


def overview(actor):
    if actor["role"] != "patient":
        deny("PATIENT_REQUIRED")
    names = {p["id"]: p["display_name"] for p in for_actor(actor)}
    with transaction() as db:
        now = db.execute("select clock_timestamp() as now").fetchone()["now"]
        row = db.execute(
            """select a.id,a.patient_id,d.display_name as doctor_name,d.specialty,
            c.name as clinic_name,c.time_zone,s.starts_at,s.ends_at
            from care.appointments a join care.slots s on s.id=a.slot_id
            join care.doctors d on d.id=s.doctor_id join care.clinics c on c.id=s.clinic_id
            where a.patient_id=any(%s) and a.state='booked' and s.starts_at>%s
            order by s.starts_at,a.id limit 1""",
            (actor["patient_ids"], now),
        ).fetchone()
        if row:
            row["patient_name"] = names[row["patient_id"]]
            row["preparation"] = _read(db, row["id"])
    audit(actor, "patient_overview", row["id"] if row else None)
    return {"server_now": now, "appointment": row}


def read(actor, id):
    with transaction() as db:
        _appointment(db, actor, id)
        out = _read(db, id)
    audit(actor, "appointment_preparation_read", id)
    return out


def save(actor, id, request):
    with transaction() as db:
        _appointment(db, actor, id, write=True)
        current = db.execute(
            "select version from care.appointment_preparations where appointment_id=%s",
            (id,),
        ).fetchone()
        if (current["version"] if current else 0) != request.expected_version:
            deny("PREPARATION_VERSION_CONFLICT", 409)
        db.execute(
            """insert into care.appointment_preparations(appointment_id,note,version)
            values(%s,%s,1) on conflict(appointment_id) do update
            set note=excluded.note,version=care.appointment_preparations.version+1,updated_at=clock_timestamp()""",
            (id, request.note.strip()),
        )
        out = _read(db, id)
    audit(actor, "appointment_preparation_saved", id)
    return out


def attach(actor, id, document_id):
    with transaction() as db:
        appointment = _appointment(db, actor, id, write=True)
        doc = db.execute(
            "select patient_id,state from care.documents where id=%s", (document_id,)
        ).fetchone()
        if not doc or doc["patient_id"] != appointment["patient_id"]:
            deny("ACCESS_DENIED")
        if doc["state"] not in {"validating", "processing", "ready", "needs_review"}:
            deny("DOCUMENT_NOT_READY", 409)
        existing = db.execute(
            "select 1 from care.appointment_documents where appointment_id=%s and document_id=%s",
            (id, document_id),
        ).fetchone()
        if (
            not existing
            and db.execute(
                "select count(*) as n from care.appointment_documents where appointment_id=%s",
                (id,),
            ).fetchone()["n"]
            >= 5
        ):
            deny("ATTACHMENT_LIMIT", 422)
        db.execute(
            "insert into care.appointment_documents(appointment_id,document_id) values(%s,%s) on conflict do nothing",
            (id, document_id),
        )
        out = _read(db, id)
    audit(actor, "appointment_document_shared", id)
    return out


def pages(actor, id, document_id):
    with transaction() as db:
        _appointment(db, actor, id)
        doc = db.execute(
            """select d.state,d.pages from care.appointment_documents ad
            join care.documents d on d.id=ad.document_id
            where ad.appointment_id=%s and ad.document_id=%s""",
            (id, document_id),
        ).fetchone()
        if not doc:
            deny("NOT_FOUND", 404)
        if doc["state"] != "ready":
            deny("DOCUMENT_NOT_READY", 409)
    audit(actor, "appointment_document_read", id)
    return {
        "items": [
            {
                "document_id": document_id,
                "page": p.get("page_number", p.get("page")),
                "text": p.get("visible_text", p.get("text")),
            }
            for p in doc["pages"]
        ]
    }
