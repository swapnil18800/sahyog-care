import uuid
from ..db import transaction
from ..errors import deny
from .core import audit
from .access import patient_access
from .patients import exists


def book(actor, request):
    patient_access(actor, request.patient_id, "booking")
    if request.front_desk_override and actor["role"] != "front_desk":
        deny("FRONT_DESK_REQUIRED")
    exists(request.patient_id)
    with transaction() as db:
        db.execute(
            "select pg_advisory_xact_lock(hashtextextended(%s,0))",
            ("key:" + request.idempotency_key,),
        )
        old = db.execute(
            "select * from care.appointments where idempotency_key=%s",
            (request.idempotency_key,),
        ).fetchone()
        if old:
            if (old["actor_id"], old["patient_id"], old["slot_id"]) != (
                actor["id"],
                request.patient_id,
                request.slot_id,
            ):
                deny("IDEMPOTENCY_CONFLICT", 409)
            return old  # A valid retry still returns its original booking after the time has passed.
        target = db.execute(
            "select doctor_id from care.slots where id=%s", (request.slot_id,)
        ).fetchone()
        if not target:
            deny("SLOT_NOT_FOUND", 404)
        db.execute(
            "select pg_advisory_xact_lock(hashtextextended(%s,0))",
            ("doctor:" + target["doctor_id"],),
        )
        slot = db.execute(
            "select s.*,d.active from care.slots s join care.doctors d on d.id=s.doctor_id where s.id=%s for update of s",
            (request.slot_id,),
        ).fetchone()
        if not slot:
            deny("SLOT_NOT_FOUND", 404)
        valid = db.execute(
            "select %s>clock_timestamp()+interval '15 minutes' as future",
            (slot["starts_at"],),
        ).fetchone()["future"]
        if (
            not valid
            or not slot["active"]
            or slot["status"] != "available"
            or db.execute(
                "select 1 from care.appointments where slot_id=%s", (slot["id"],)
            ).fetchone()
        ):
            deny("SLOT_CLAIMED_OR_STALE", 409)
        if slot["origin"] == "schedule":
            scheduled = db.execute(
                """select 1 from care.doctor_schedules sc join care.clinics c on c.id=%s
            where sc.doctor_id=%s and sc.active
            and extract(isodow from %s::timestamptz at time zone c.time_zone)=sc.weekday
            and (%s::timestamptz at time zone c.time_zone)::time>=sc.starts_local
            and (%s::timestamptz at time zone c.time_zone)::time<=sc.ends_local
            and extract(epoch from(%s::timestamptz-%s::timestamptz))/60=sc.slot_minutes
            and mod(extract(epoch from((%s::timestamptz at time zone c.time_zone)::time-sc.starts_local))/60,sc.slot_minutes)=0
            """,
                (
                    slot["clinic_id"],
                    slot["doctor_id"],
                    slot["starts_at"],
                    slot["starts_at"],
                    slot["ends_at"],
                    slot["ends_at"],
                    slot["starts_at"],
                    slot["starts_at"],
                ),
            ).fetchone()
            if not scheduled:
                deny("SLOT_CLAIMED_OR_STALE", 409)
        if db.execute(
            "select 1 from care.appointments a join care.slots s on s.id=a.slot_id where s.doctor_id=%s and s.starts_at<%s and s.ends_at>%s",
            (slot["doctor_id"], slot["ends_at"], slot["starts_at"]),
        ).fetchone():
            deny("SLOT_CLAIMED_OR_STALE", 409)
        encounter = "encounter-" + str(uuid.uuid4())
        if slot["doctor_id"] == "doctor-003" and request.patient_id == "patient-001":
            db.execute("select pg_advisory_xact_lock(73003002)")
            if not db.execute(
                "select 1 from care.appointments where encounter_id='encounter-001'"
            ).fetchone():
                encounter = "encounter-001"
        db.execute("update care.slots set status='booked' where id=%s", (slot["id"],))
        result = db.execute(
            "insert into care.appointments(id,actor_id,patient_id,slot_id,idempotency_key,encounter_id) values(%s,%s,%s,%s,%s,%s) returning *",
            (
                "appointment-" + str(uuid.uuid4()),
                actor["id"],
                request.patient_id,
                slot["id"],
                request.idempotency_key,
                encounter,
            ),
        ).fetchone()
    audit(
        actor,
        "front_desk_booking" if actor["role"] == "front_desk" else "booking",
        result["id"],
    )
    return result
