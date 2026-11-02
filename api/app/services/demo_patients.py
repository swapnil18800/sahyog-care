"""Operator-only, once-per-profile synthetic booking examples; never rewrites visits."""

import uuid
from datetime import timedelta
from psycopg.types.json import Jsonb
from ..db import transaction
from .booking import claimable_slot


def seed_visits(scenarios):
    with transaction() as db:
        db.execute("select pg_advisory_xact_lock(73003004)")
        now = db.execute("select clock_timestamp() as now").fetchone()["now"]
        for scenario in scenarios:
            if db.execute(
                "select 1 from care.fixtures where kind='demo_seed_state' and id=%s",
                (scenario["id"],),
            ).fetchone():
                continue
            pid, aid = scenario["patient_id"], scenario["actor_id"]
            for index, doctor in enumerate(scenario["past_doctors"]):
                db.execute(
                    "select pg_advisory_xact_lock(hashtextextended(%s,0))",
                    ("doctor:" + doctor,),
                )
                clinic = db.execute(
                    "select clinic_id from care.doctors where id=%s", (doctor,)
                ).fetchone()["clinic_id"]
                starts = (now - timedelta(days=42 - index * 14)).replace(
                    hour=5, minute=17, second=0, microsecond=0
                )
                ends = starts + timedelta(minutes=30)
                if db.execute(
                    "select 1 from care.slots s join care.appointments a on a.slot_id=s.id where s.doctor_id=%s and a.state='booked' and s.starts_at<%s and s.ends_at>%s",
                    (doctor, ends, starts),
                ).fetchone():
                    continue
                slot = "slot-demo-" + pid + "-" + str(index)
                db.execute(
                    "insert into care.slots(id,doctor_id,clinic_id,starts_at,ends_at,status) values(%s,%s,%s,%s,%s,'booked') on conflict do nothing",
                    (slot, doctor, clinic, starts, ends),
                )
                db.execute(
                    "insert into care.appointments(id,actor_id,patient_id,slot_id,original_slot_id,idempotency_key,encounter_id) values(%s,%s,%s,%s,%s,%s,%s) on conflict do nothing",
                    (
                        "appointment-demo-" + pid + "-" + str(index),
                        aid,
                        pid,
                        slot,
                        slot,
                        "demo-history-" + pid + "-" + str(index),
                        "encounter-demo-" + pid + "-" + str(index),
                    ),
                )
            doctor = scenario["next_doctor"]
            db.execute(
                "select pg_advisory_xact_lock(hashtextextended(%s,0))",
                ("doctor:" + doctor,),
            )
            slot = db.execute(
                """select s.id from care.slots s join care.doctors d on d.id=s.doctor_id
              where s.doctor_id=%s and d.active and s.status='available' and s.starts_at>clock_timestamp()+interval '15 minutes'
              and s.starts_at<clock_timestamp()+interval '7 days'
              and not exists(select 1 from care.appointments a join care.slots other on other.id=a.slot_id where a.state='booked' and other.doctor_id=s.doctor_id and other.starts_at<s.ends_at and other.ends_at>s.starts_at)
              order by s.starts_at limit 1""",
                (doctor,),
            ).fetchone()
            if slot:
                claimable_slot(db, slot["id"])
                db.execute(
                    "update care.slots set status='booked' where id=%s", (slot["id"],)
                )
                db.execute(
                    "insert into care.appointments(id,actor_id,patient_id,slot_id,original_slot_id,idempotency_key,encounter_id) values(%s,%s,%s,%s,%s,%s,%s)",
                    (
                        "appointment-demo-" + pid + "-next",
                        aid,
                        pid,
                        slot["id"],
                        slot["id"],
                        "demo-next-" + pid,
                        "encounter-" + str(uuid.uuid4()),
                    ),
                )
            db.execute(
                "insert into care.fixtures(kind,id,payload) values('demo_seed_state',%s,%s)",
                (
                    scenario["id"],
                    Jsonb(
                        {
                            "synthetic": True,
                            "seeded_at": now.isoformat(),
                            "future_seeded": bool(slot),
                        }
                    ),
                ),
            )
