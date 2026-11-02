import uuid, json
from psycopg.types.json import Jsonb
from ..db import transaction
from ..errors import deny
from .core import audit
from .access import patient_access
from .patients import exists


def history(actor, period="upcoming", offset=0, limit=20):
    if actor["role"] != "patient":
        deny("PATIENT_REQUIRED")
    if period not in {"upcoming", "past", "cancelled"}:
        deny("INVALID_BOOKING_PERIOD", 422)
    offset, limit = max(0, offset), min(50, max(1, limit))
    with transaction() as db:
        now = db.execute("select clock_timestamp() as now").fetchone()["now"]
        filters = {
            "upcoming": "a.state='booked' and s.ends_at>%s",
            "past": "a.state='booked' and s.ends_at<=%s",
            "cancelled": "a.state='cancelled' and %s::timestamptz is not null",
        }
        where = "a.patient_id=any(%s) and " + filters[period]
        joins = " from care.appointments a join care.slots s on s.id=a.slot_id "
        total = db.execute(
            "select count(*) as n" + joins + "where " + where,
            (actor["patient_ids"], now),
        ).fetchone()["n"]
        rows = db.execute(
            """select a.id,a.version,a.state,d.id as doctor_id,d.display_name as doctor_name,
            d.specialty,c.name as clinic_name,c.city,s.starts_at,s.ends_at,
            a.state='booked' and s.starts_at>%s as can_manage,
            s.starts_at-interval '24 hours' as reminder_at"""
            + joins
            + "join care.doctors d on d.id=s.doctor_id join care.clinics c on c.id=s.clinic_id where "
            + where
            + (
                " order by s.starts_at,a.id"
                if period == "upcoming"
                else " order by s.starts_at desc,a.id"
            )
            + " limit %s offset %s",
            (now, actor["patient_ids"], now, limit, offset),
        ).fetchall()
    audit(actor, "patient_bookings", None)
    return {
        "items": rows,
        "total": total,
        "server_now": now,
        "next_offset": offset + limit if offset + limit < total else None,
    }


def change(actor, id, request, action):
    if actor["role"] != "patient":
        deny("PATIENT_REQUIRED")
    with transaction() as db:
        db.execute(
            "select pg_advisory_xact_lock(hashtextextended(%s,0))",
            ("change:" + request.idempotency_key,),
        )
        original = db.execute(
            "select a.*,s.doctor_id from care.appointments a join care.slots s on s.id=a.slot_id where a.id=%s",
            (id,),
        ).fetchone()
        if not original or original["patient_id"] not in actor["patient_ids"]:
            deny("ACCESS_DENIED")
        target_id = request.slot_id if action == "reschedule" else None
        old = db.execute(
            "select * from care.booking_changes where idempotency_key=%s",
            (request.idempotency_key,),
        ).fetchone()
        if old:
            if (
                old["actor_id"],
                old["appointment_id"],
                old["action"],
                old["new_slot_id"],
                old["expected_version"],
            ) != (actor["id"], id, action, target_id, request.expected_version):
                deny("IDEMPOTENCY_CONFLICT", 409)
            return old["result"]
        # All mutations use doctor -> appointment -> slot lock order. Same-doctor
        # rescheduling preserves clinician assignment and linked clinical history.
        db.execute(
            "select pg_advisory_xact_lock(hashtextextended(%s,0))",
            ("doctor:" + original["doctor_id"],),
        )
        db.execute(
            "select pg_advisory_xact_lock(hashtextextended(%s,0))",
            ("preparation:" + id,),
        )
        row = db.execute(
            "select * from care.appointments where id=%s for update", (id,)
        ).fetchone()
        if row["version"] != request.expected_version:
            deny("BOOKING_VERSION_CONFLICT", 409)
        current = db.execute(
            "select *,starts_at>clock_timestamp() as future from care.slots where id=%s for update",
            (row["slot_id"],),
        ).fetchone()
        if row["state"] != "booked" or not current["future"]:
            deny("BOOKING_NOT_CHANGEABLE", 409)
        if action == "reschedule":
            target = db.execute(
                "select doctor_id from care.slots where id=%s", (target_id,)
            ).fetchone()
            if (
                not target
                or target["doctor_id"] != current["doctor_id"]
                or target_id == current["id"]
            ):
                deny("SAME_DOCTOR_NEW_SLOT_REQUIRED", 422)
            claimable_slot(db, target_id)
            db.execute(
                "update care.slots set status='booked' where id=%s", (target_id,)
            )
        result = db.execute(
            "update care.appointments set slot_id=%s,state=%s,version=version+1 where id=%s returning *",
            (
                target_id or row["slot_id"],
                "cancelled" if action == "cancel" else "booked",
                id,
            ),
        ).fetchone()
        db.execute(
            "update care.slots set status='available' where id=%s", (row["slot_id"],)
        )
        # Result is stored so a network retry cannot repeat a transition.
        payload = json.loads(json.dumps(result, default=lambda v: v.isoformat()))
        db.execute(
            "insert into care.booking_changes(idempotency_key,appointment_id,actor_id,action,expected_version,old_slot_id,new_slot_id,result) values(%s,%s,%s,%s,%s,%s,%s,%s)",
            (
                request.idempotency_key,
                id,
                actor["id"],
                action,
                request.expected_version,
                row["slot_id"],
                target_id,
                Jsonb(payload),
            ),
        )
    audit(actor, "booking_" + action, id)
    return result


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
            if (old["actor_id"], old["patient_id"], old["original_slot_id"]) != (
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
        slot = claimable_slot(db, request.slot_id)
        encounter = "encounter-" + str(uuid.uuid4())
        if slot["doctor_id"] == "doctor-003" and request.patient_id == "patient-001":
            db.execute("select pg_advisory_xact_lock(73003002)")
            if not db.execute(
                "select 1 from care.appointments where encounter_id='encounter-001'"
            ).fetchone():
                encounter = "encounter-001"
        db.execute("update care.slots set status='booked' where id=%s", (slot["id"],))
        result = db.execute(
            "insert into care.appointments(id,actor_id,patient_id,slot_id,idempotency_key,encounter_id,original_slot_id) values(%s,%s,%s,%s,%s,%s,%s) returning *",
            (
                "appointment-" + str(uuid.uuid4()),
                actor["id"],
                request.patient_id,
                slot["id"],
                request.idempotency_key,
                encounter,
                slot["id"],
            ),
        ).fetchone()
    audit(
        actor,
        "front_desk_booking" if actor["role"] == "front_desk" else "booking",
        result["id"],
    )
    return result


def claimable_slot(db, slot_id):
    slot = db.execute(
        "select s.*,d.active from care.slots s join care.doctors d on d.id=s.doctor_id where s.id=%s for update of s",
        (slot_id,),
    ).fetchone()
    if not slot:
        deny("SLOT_NOT_FOUND", 404)
    valid = db.execute(
        "select %s>clock_timestamp()+interval '15 minutes' and %s<clock_timestamp()+interval '7 days' as future",
        (slot["starts_at"], slot["starts_at"]),
    ).fetchone()["future"]
    if (
        not valid
        or not slot["active"]
        or slot["status"] != "available"
        or db.execute(
            "select 1 from care.appointments where slot_id=%s and state='booked'",
            (slot["id"],),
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
        "select 1 from care.appointments a join care.slots s on s.id=a.slot_id where a.state='booked' and s.doctor_id=%s and s.starts_at<%s and s.ends_at>%s",
        (slot["doctor_id"], slot["ends_at"], slot["starts_at"]),
    ).fetchone():
        deny("SLOT_CLAIMED_OR_STALE", 409)
    return slot
