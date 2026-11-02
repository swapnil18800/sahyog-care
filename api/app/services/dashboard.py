"""Role-owned summaries and sourced education; no inferred care or medicine plan."""

from ..db import transaction
from ..errors import deny
from . import booking, patients, records, reception
from .core import audit

SUPPORT = {
    "Type 2 diabetes mellitus": (
        "Blood sugar support",
        "https://www.nhs.uk/conditions/type-2-diabetes/treatment/",
        [
            "Build meals around a varied, balanced diet and discuss changes that fit your routine with your care team.",
            "Keep your regular diabetes checks and bring questions or readings your clinician has asked you to track.",
        ],
    ),
    "Essential hypertension": (
        "Blood pressure support",
        "https://www.nhs.uk/conditions/high-blood-pressure/",
        [
            "A balanced diet with less salt can support blood pressure management.",
            "Keep a record of blood pressure readings if your clinician has asked you to monitor them.",
        ],
    ),
    "Primary hypothyroidism": (
        "Thyroid follow-up",
        "https://www.nhs.uk/conditions/underactive-thyroid-hypothyroidism/",
        [
            "Keep the thyroid blood-test appointments arranged by your clinician.",
            "Note changes such as tiredness or feeling cold, and discuss them at your next review.",
        ],
    ),
    "Seasonal allergic rhinitis": (
        "Know your triggers",
        "https://www.nhs.uk/conditions/allergic-rhinitis/",
        [
            "Notice patterns around pollen, dust or pets and reduce exposure to known triggers when practical.",
            "If symptoms affect sleep or everyday activities, discuss them with a clinician.",
        ],
    ),
}


VISIT_SUPPORT = {
    "Cardiology": (
        "Preparing for your cardiology visit",
        "https://www.nhs.uk/conditions/high-blood-pressure/",
        [
            "Balanced meals with less salt can support heart health. Discuss changes that suit you with your care team.",
            "Bring blood-pressure readings if your clinician has already asked you to track them.",
            "Ask which activity is appropriate for your health and fitness before changing your exercise routine.",
        ],
    ),
    "Endocrinology": (
        "Make the most of your endocrinology visit",
        "https://www.nhs.uk/tests-and-treatments/blood-tests/",
        [
            "Bring recent test results and any readings your care team has asked you to record.",
            "Write down changes in energy, sleep or daily routines that you want to discuss.",
            "Keep planned follow-up checks and ask your clinician which everyday habits fit your needs.",
        ],
    ),
    "Allergy and immunology": (
        "Get ready for your allergy visit",
        "https://www.nhs.uk/conditions/allergic-rhinitis/",
        [
            "Note when symptoms appear and any patterns around pollen, dust, pets or other exposures.",
            "Reduce exposure to triggers you already know when practical.",
            "Tell your clinician if symptoms are affecting sleep or your usual activities.",
        ],
    ),
    "Internal medicine": (
        "A clearer conversation with your doctor",
        "https://www.nhs.uk/tests-and-treatments/nhs-health-check/",
        [
            "Bring the questions that matter most to you and any records you want to discuss.",
            "Think about your sleep, meals and activity so you can discuss realistic everyday changes.",
            "Ask your clinician what follow-up checks are appropriate for you.",
        ],
    ),
}


def visit_support(upcoming):
    """Upcoming specialty is context for education, never evidence of a diagnosis."""
    if not upcoming:
        return []
    visit = upcoming[0]
    support = VISIT_SUPPORT.get(visit["specialty"])
    if not support:
        return []
    return [
        {
            "appointment_id": visit["id"],
            "specialty": visit["specialty"],
            "title": support[0],
            "tips": support[2],
            "source_url": support[1],
        }
    ]


def profile(actor):
    owned = patients.for_actor(actor)
    name = actor.get("username", "Account")
    if actor["role"] == "patient" and owned:
        value = owned[0]["display_name"]
        if value != "My patient profile":
            name = value
    elif actor["role"] == "doctor":
        with transaction() as db:
            row = db.execute(
                "select display_name from care.doctors where id=%s",
                (actor.get("doctor_id"),),
            ).fetchone()
            if row:
                name = row["display_name"]
    return {
        "id": actor["id"],
        "role": actor["role"],
        "username": actor.get("username", "account"),
        "display_name": name,
        "role_label": {
            "patient": "Patient",
            "doctor": "Doctor",
            "front_desk": "Frontdesk",
            "caregiver": "Caregiver",
            "compliance": "Audit",
        }.get(actor["role"], "Account"),
        "patients": owned,
    }


def patient(actor):
    if actor["role"] != "patient":
        deny("PATIENT_REQUIRED")
    upcoming, past = booking.history(actor, "upcoming", 0, 3), booking.history(
        actor, "past", 0, 3
    )
    cancelled = booking.history(actor, "cancelled", 0, 1)
    docs = [
        doc for pid in actor["patient_ids"] for doc in records.documents(actor, pid)
    ]
    with transaction() as db:
        cases = db.execute(
            "select id,condition from care.clinical_cases where patient_id=any(%s) order by id",
            (actor["patient_ids"],),
        ).fetchall()
        doctors = db.execute(
            """select d.id,d.display_name,d.specialty,c.city,count(*)::integer as past_bookings,
            max(s.starts_at) as last_booked_at from care.appointments a join care.slots s on s.id=a.slot_id
            join care.doctors d on d.id=s.doctor_id join care.clinics c on c.id=s.clinic_id
            where a.patient_id=any(%s) and a.state='booked' and s.ends_at<=clock_timestamp()
            group by d.id,c.city order by count(*) desc,max(s.starts_at) desc limit 3""",
            (actor["patient_ids"],),
        ).fetchall()
    conditions = []
    for case in cases:
        support = SUPPORT.get(case["condition"])
        conditions.append(
            {
                "id": case["id"],
                "condition": case["condition"],
                "support_title": (
                    support[0] if support else "Prepare for your next visit"
                ),
                "source_url": support[1] if support else None,
                "tips": support[2] if support else [],
                "clinical_approved": False,
            }
        )
    audit(actor, "patient_dashboard", None)
    return {
        "server_now": upcoming["server_now"],
        "display_name": profile(actor)["display_name"],
        "upcoming_count": upcoming["total"],
        "past_count": past["total"],
        "cancelled_count": cancelled["total"],
        "record_count": len(docs),
        "upcoming": upcoming["items"],
        "past": past["items"],
        "doctors": doctors,
        "conditions": conditions,
        "visit_support": visit_support(upcoming["items"]),
        "documents": docs[:3],
    }


def staff(actor):
    if actor["role"] == "front_desk":
        desk = reception.workspace(actor)
        items = desk["appointments"]
        with transaction() as db:
            next_items = db.execute(
                """select a.id,a.patient_id,a.state,s.starts_at,s.ends_at,d.display_name as doctor_name,c.name as clinic_name
                from care.appointments a join care.slots s on s.id=a.slot_id join care.doctors d on d.id=s.doctor_id
                join care.clinics c on c.id=s.clinic_id where a.patient_id=any(%s) and a.state='booked' and s.ends_at>clock_timestamp()
                order by s.starts_at limit 6""",
                (actor["patient_ids"],),
            ).fetchall()
        names = {p["id"]: p["display_name"] for p in desk["patients"]}
        for row in next_items:
            row["patient_name"] = names.get(row["patient_id"], "Assigned patient")
        return {
            "role": "front_desk",
            "display_name": profile(actor)["display_name"],
            "server_now": desk["server_now"],
            "stats": [
                {"label": "Today's bookings", "value": len(items)},
                {"label": "Assigned patients", "value": len(desk["patients"])},
                {
                    "label": "Upcoming today",
                    "value": sum(
                        a["state"] == "booked" and a["starts_at"] > desk["server_now"]
                        for a in items
                    ),
                },
            ],
            "appointments": next_items,
            "can_open_consultation": False,
        }
    if actor["role"] != "doctor":
        deny("DOCTOR_REQUIRED")
    with transaction() as db:
        now = db.execute("select clock_timestamp() as now").fetchone()["now"]
        scope = (actor.get("doctor_id"),)
        stats = db.execute(
            """select count(distinct a.patient_id)::integer as patients,
              count(*) filter(where a.state='booked' and s.ends_at>clock_timestamp())::integer as upcoming,
              count(*) filter(where a.state='booked' and (s.starts_at at time zone 'Asia/Kolkata')::date=(clock_timestamp() at time zone 'Asia/Kolkata')::date)::integer as today
              from care.appointments a join care.slots s on s.id=a.slot_id where s.doctor_id=%s""",
            scope,
        ).fetchone()
        rows = db.execute(
            """select a.id,a.patient_id,a.state,s.starts_at,s.ends_at,d.display_name as doctor_name,c.name as clinic_name,
              coalesce(p.payload->>'display_name',pp.display_name,'Assigned patient') as patient_name
              from care.appointments a join care.slots s on s.id=a.slot_id join care.doctors d on d.id=s.doctor_id
              join care.clinics c on c.id=s.clinic_id left join care.fixtures p on p.kind='patients' and p.id=a.patient_id
              left join care.patient_profiles pp on pp.id=a.patient_id
              where s.doctor_id=%s and a.state='booked' and s.ends_at>clock_timestamp() order by s.starts_at limit 6""",
            scope,
        ).fetchall()
        ready = db.execute(
            """select 1 from care.fixtures e join care.appointments a on a.encounter_id=e.id
              join care.slots s on s.id=a.slot_id where e.kind='encounters' and e.id='encounter-001' and s.doctor_id=%s and e.payload->>'doctor_id'=%s""",
            (actor.get("doctor_id"), actor.get("doctor_id")),
        ).fetchone()
    audit(actor, "doctor_dashboard", None)
    return {
        "role": "doctor",
        "display_name": profile(actor)["display_name"],
        "server_now": now,
        "stats": [
            {"label": "Today's appointments", "value": stats["today"]},
            {"label": "Upcoming appointments", "value": stats["upcoming"]},
            {"label": "Assigned patients", "value": stats["patients"]},
        ],
        "appointments": rows,
        "can_open_consultation": bool(ready),
    }
