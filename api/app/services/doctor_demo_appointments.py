"""Once-per-doctor synthetic roster appointments over the existing three patient fixtures.

This is an explicit operator setup projection, not a new clinical corpus. It never
refreshes yesterday's sample visits, reopens cancelled slots, or changes existing visits.
"""

import uuid
from psycopg.types.json import Jsonb
from ..db import transaction
from .booking import claimable_slot

PATIENTS = {
    "patient-001": "patient-actor-001",
    "patient-002": "patient-actor-002",
    "patient-003": "patient-actor-003",
}
SPECIALTY_CONDITIONS = {
    "Endocrinology": {"Type 2 diabetes mellitus", "Primary hypothyroidism"},
    "Cardiology": {"Essential hypertension"},
    "Allergy and immunology": {"Seasonal allergic rhinitis"},
    "Internal medicine": {
        "Type 2 diabetes mellitus",
        "Essential hypertension",
        "Primary hypothyroidism",
        "Seasonal allergic rhinitis",
    },
}


def seed_doctor_appointments():
    with transaction() as db:
        db.execute("select pg_advisory_xact_lock(73003008)")
        doctors = db.execute(
            "select id,specialty from care.doctors where active order by id"
        ).fetchall()
        cases = db.execute(
            "select patient_id,condition from care.clinical_cases where patient_id=any(%s)",
            (list(PATIENTS),),
        ).fetchall()
        patient_conditions = {
            pid: {c["condition"] for c in cases if c["patient_id"] == pid}
            for pid in PATIENTS
        }
        for doctor in doctors:
            marker = "doctor-roster-visits-v1-" + doctor["id"]
            if db.execute(
                "select 1 from care.fixtures where kind='demo_seed_state' and id=%s",
                (marker,),
            ).fetchone():
                continue
            db.execute(
                "select pg_advisory_xact_lock(hashtextextended(%s,0))",
                ("doctor:" + doctor["id"],),
            )
            existing = db.execute(
                """select count(*)::integer as n from care.appointments a join care.slots s on s.id=a.slot_id
                where s.doctor_id=%s and a.state='booked' and s.ends_at>clock_timestamp()""",
                (doctor["id"],),
            ).fetchone()["n"]
            allowed = SPECIALTY_CONDITIONS.get(doctor["specialty"], set())
            patients = [pid for pid in PATIENTS if patient_conditions[pid] & allowed]
            if not patients:
                continue
            slots = db.execute(
                """select id,starts_at,ends_at,(starts_at at time zone 'Asia/Kolkata')::date as day
                from care.slots where doctor_id=%s and status='available'
                and starts_at>clock_timestamp()+interval '15 minutes' and starts_at<clock_timestamp()+interval '7 days'
                order by starts_at""",
                (doctor["id"],),
            ).fetchall()
            # Prefer the first two working dates. One per date is chosen first, then
            # another nearby slot fills the brief without silently inventing Sunday hours.
            days = sorted({s["day"] for s in slots})[:2]
            per_day = [[s for s in slots if s["day"] == day] for day in days]
            ordered = [
                items[index]
                for index in range(max((len(items) for items in per_day), default=0))
                for items in per_day
                if index < len(items)
            ]
            ordered.extend(s for s in slots if s not in ordered)
            added = 0
            target = max(0, 3 - existing)
            for slot in ordered:
                if added >= target:
                    break
                if db.execute(
                    """select 1 from care.appointments a join care.slots s on s.id=a.slot_id
                    where a.state='booked' and s.doctor_id=%s and s.starts_at<%s and s.ends_at>%s""",
                    (doctor["id"], slot["ends_at"], slot["starts_at"]),
                ).fetchone():
                    continue
                eligible = [
                    pid
                    for pid in patients
                    if not db.execute(
                        """select 1 from care.appointments a join care.slots s on s.id=a.slot_id
                    where a.patient_id=%s and a.state='booked' and s.starts_at<%s and s.ends_at>%s""",
                        (pid, slot["ends_at"], slot["starts_at"]),
                    ).fetchone()
                ]
                if not eligible:
                    continue
                # Rotate eligible patients without inventing a new diagnosis or history.
                pid = eligible[added % len(eligible)]
                claimable_slot(db, slot["id"])
                db.execute(
                    "update care.slots set status='booked' where id=%s", (slot["id"],)
                )
                ident = f'appointment-doctor-demo-{doctor["id"]}-{added}'
                db.execute(
                    """insert into care.appointments(id,actor_id,patient_id,slot_id,original_slot_id,idempotency_key,encounter_id)
                    values(%s,%s,%s,%s,%s,%s,%s)""",
                    (
                        ident,
                        PATIENTS[pid],
                        pid,
                        slot["id"],
                        slot["id"],
                        marker + "-" + str(added),
                        "encounter-" + str(uuid.uuid4()),
                    ),
                )
                added += 1
            if existing or added:
                db.execute(
                    "insert into care.fixtures(kind,id,payload) values('demo_seed_state',%s,%s)",
                    (
                        marker,
                        Jsonb(
                            {
                                "synthetic": True,
                                "doctor_id": doctor["id"],
                                "created_appointments": added,
                                "existing_future_appointments": existing,
                                "policy": "once_per_doctor_no_rewrites",
                            }
                        ),
                    ),
                )
