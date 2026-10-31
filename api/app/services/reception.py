"""Reception-only administrative data. No clinical content or global patient lookup."""

from datetime import date
from ..db import transaction
from ..errors import deny
from .core import audit


def workspace(actor, on_date: date | None = None):
    if actor["role"] != "front_desk":
        deny("FRONT_DESK_REQUIRED")
    scope = actor["patient_ids"]
    with transaction() as db:
        clock = db.execute(
            "select clock_timestamp() as now,(clock_timestamp() at time zone 'Asia/Kolkata')::date as today"
        ).fetchone()
        day = on_date or clock["today"]
        seeded = db.execute(
            "select id,payload->>'display_name' as display_name from care.fixtures where kind='patients' and id=any(%s)",
            (scope,),
        ).fetchall()
        registered = db.execute(
            "select id,display_name from care.patient_profiles where id=any(%s)",
            (scope,),
        ).fetchall()
        patients = sorted(
            seeded + registered, key=lambda p: (p["display_name"], p["id"])
        )
        names = {p["id"]: p["display_name"] for p in patients}
        # Includes self-booked and staff-booked appointments for permitted patients.
        # Explicit column projection avoids returning diagnosis, medication or notes.
        rows = db.execute(
            """select a.id,a.patient_id,a.state,s.starts_at,s.ends_at,
           d.display_name as doctor_name,c.name as clinic_name,
           case when creator.role='front_desk' then 'Reception' when creator.role='patient' then 'Patient' else 'Staff' end as booked_via
           from care.appointments a join care.slots s on s.id=a.slot_id
           join care.doctors d on d.id=s.doctor_id join care.clinics c on c.id=s.clinic_id
           join care.actors creator on creator.id=a.actor_id
           where a.patient_id=any(%s)
           and s.starts_at>=(%s::date::timestamp at time zone 'Asia/Kolkata')
           and s.starts_at<((%s::date+1)::timestamp at time zone 'Asia/Kolkata')
           order by s.starts_at,a.id limit 501""",
            (scope, day, day),
        ).fetchall()
    for row in rows:
        row["patient_name"] = names.get(row["patient_id"], "Assigned patient")
    audit(actor, "front_desk_schedule", None)
    return {
        "date": day,
        "today": clock["today"],
        "server_now": clock["now"],
        "patients": patients,
        "appointments": rows[:500],
        "truncated": len(rows) > 500,
    }
