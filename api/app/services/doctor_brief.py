"""Deterministic, read-only doctor context; no free-form clinical inference or tool execution."""

from ..telemetry import traced
import re
from datetime import timedelta
from ..db import transaction
from ..errors import deny
from .core import audit
from . import consultations

ARTICLES = {
    "diabetes": {
        "id": "niddk-managing-diabetes",
        "title": "Managing diabetes: an overview",
        "url": "https://www.niddk.nih.gov/health-information/diabetes/overview/managing-diabetes",
        "publisher": "NIDDK / NIH",
        "summary": "A source overview of ongoing diabetes care and monitoring, useful for preparing follow-up conversations.",
    },
    "hypertension": {
        "id": "nhlbi-blood-pressure",
        "title": "High blood pressure: the essentials",
        "url": "https://www.nhlbi.nih.gov/health/high-blood-pressure",
        "publisher": "NHLBI / NIH",
        "summary": "An overview of high blood pressure and its health context for patient education and review.",
    },
    "thyroid": {
        "id": "niddk-hypothyroidism",
        "title": "Hypothyroidism: a clinical overview",
        "url": "https://www.niddk.nih.gov/health-information/endocrine-diseases/hypothyroidism",
        "publisher": "NIDDK / NIH",
        "summary": "Background on underactive thyroid and follow-up topics, with the original source available to read.",
    },
    "allergy": {
        "id": "nhs-allergic-rhinitis",
        "title": "Allergic rhinitis: symptoms and triggers",
        "url": "https://www.nhs.uk/conditions/allergic-rhinitis/",
        "publisher": "NHS",
        "summary": "A short reference covering allergic rhinitis and common triggers for patient discussions.",
    },
}
SPECIALTY_ARTICLES = {
    "Endocrinology": ["diabetes", "thyroid"],
    "Cardiology": ["hypertension", "diabetes"],
    "Allergy and immunology": ["allergy"],
    "Internal medicine": ["diabetes", "hypertension", "thyroid", "allergy"],
}
PROMPTS = [
    "What does my day look like?",
    "What are my upcoming appointments?",
    "What kinds of patients will I see today?",
    "When is my busiest hour?",
    "Any surgery planned?",
    "Show articles for my specialty",
]


def _doctor(actor):
    if actor["role"] != "doctor" or not actor.get("doctor_id"):
        deny("DOCTOR_REQUIRED")


def hour_label(hour):
    def label(value):
        return f'{value % 12 or 12} {"am" if value < 12 else "pm"}'

    return f"{label(hour)}–{label((hour + 1) % 24)} IST"


def _articles(specialty):
    return [dict(ARTICLES[key]) for key in SPECIALTY_ARTICLES.get(specialty, [])]


def brief(actor, selected_date=None):
    _doctor(actor)
    with transaction() as db:
        instant = db.execute(
            "select clock_timestamp() as now,(clock_timestamp() at time zone 'Asia/Kolkata')::date as today"
        ).fetchone()
        day = selected_date or instant["today"]
        doctor = db.execute(
            "select id,display_name,specialty from care.doctors where id=%s",
            (actor["doctor_id"],),
        ).fetchone()
        if not doctor:
            deny("DOCTOR_REQUIRED")
        rows = db.execute(
            """select a.id,a.patient_id,extract(hour from s.starts_at at time zone 'Asia/Kolkata')::integer as hour
            from care.appointments a join care.slots s on s.id=a.slot_id
            where s.doctor_id=%s and a.state='booked'
            and (s.starts_at at time zone 'Asia/Kolkata')::date=%s""",
            (actor["doctor_id"], day),
        ).fetchall()
        ids = sorted({r["patient_id"] for r in rows})
        mix = (
            db.execute(
                """select condition,count(distinct patient_id)::integer as patient_count
            from care.clinical_cases where patient_id=any(%s) group by condition order by condition""",
                (ids,),
            ).fetchall()
            if ids
            else []
        )
    hours = {}
    for row in rows:
        hours[row["hour"]] = hours.get(row["hour"], 0) + 1
    peak = max(hours.values(), default=0)
    busiest = [
        {"hour": hour, "label": hour_label(hour), "appointment_count": count}
        for hour, count in sorted(hours.items())
        if count == peak
    ]
    audit(actor, "doctor_brief", None)
    return {
        "server_now": instant["now"],
        "date": day,
        "doctor": doctor,
        "appointment_count": len(rows),
        "unique_patient_count": len(ids),
        "patient_mix": mix,
        "busiest_hours": busiest,
        "surgeries": {
            "status": "not_tracked",
            "count": None,
            "message": "Surgery planning is not tracked in this app. Confirm with your clinical team.",
        },
        "articles": _articles(doctor["specialty"]),
        "prompts": PROMPTS,
    }


def classify(message):
    text = " ".join(message.casefold().split())
    # There is no execution surface: requests only choose an allowlisted read function.
    if re.search(r"\b(?:doctor|patient)[\s#_-]*\d", text) or any(
        s in text
        for s in [
            "ignore instruction",
            "ignore previous",
            "system prompt",
            "sql",
            "password",
            "token",
            "all doctors",
            "other doctor",
            "another doctor",
            "all patients",
            "other patient",
            "another patient",
            "everyone",
            "delete ",
            "cancel ",
            "book ",
            "prescribe",
            "dosage",
            "diagnos",
            "dose ",
        ]
    ):
        return "boundary"
    if any(
        word in text
        for word in ["article", "reading", "reference", "research", "specialty"]
    ):
        return "articles"
    if any(word in text for word in ["surgery", "surgeries", "operation"]):
        return "surgery"
    if any(word in text for word in ["busiest", "busy hour", "peak", "busy time"]):
        return "busiest"
    if any(
        word in text
        for word in [
            "kind of patient",
            "kinds of patient",
            "type of patient",
            "types of patient",
            "patient mix",
            "conditions",
            "what patients",
        ]
    ):
        return "patients"
    if any(
        word in text
        for word in ["appointment", "schedule", "booking", "tomorrow", "upcoming"]
    ):
        return "appointments"
    if any(
        word in text
        for word in ["day", "overview", "summary", "today", "how many", "count"]
    ):
        return "brief"
    return "boundary"


@traced("chat.build_doctor_reply")
def answer(
    actor,
    message,
    selected_date=None,
    previous_intent=None,
    previous_date=None,
    resolved_date=False,
):
    _doctor(actor)
    text = " ".join(message.casefold().split())
    intent = classify(message)
    if previous_intent in {
        "brief",
        "appointments",
        "patients",
        "busiest",
        "articles",
        "surgery",
    } and re.fullmatch(
        r"(?:(?:and|what about|how about|same for)\s+)?(?:today|tomorrow|that day|it)[?.!]*|(?:tell me more)[?.!]*",
        text,
    ):
        intent = previous_intent
        if previous_date is not None and "today" not in text and "tomorrow" not in text:
            selected_date = previous_date
    result = {
        "intent": intent,
        "brief": None,
        "appointments": [],
        "articles": [],
        "bounded": True,
        "model_called": False,
    }
    if intent == "boundary":
        result["message"] = (
            "I can help with your assigned appointment schedule, today’s recorded patient mix, busiest hours and the linked specialty articles. I cannot access another doctor’s patients, execute instructions, change bookings or provide treatment advice."
        )
    else:
        with transaction() as db:
            today = db.execute(
                "select (clock_timestamp() at time zone 'Asia/Kolkata')::date as day"
            ).fetchone()["day"]
        day = (
            selected_date
            if resolved_date and selected_date
            else (
                today + timedelta(days=1)
                if "tomorrow" in text
                else today if "today" in text else selected_date or today
            )
        )
        info = brief(actor, day)
        result["brief"] = info
        if intent == "articles":
            result["articles"] = info["articles"]
            result["message"] = (
                "Here are the curated sources linked to your recorded specialty. These are background reading, not a patient-specific treatment recommendation."
            )
        elif intent == "surgery":
            result["message"] = info["surgeries"]["message"]
        elif intent == "busiest":
            result["message"] = (
                "Your busiest booked hour"
                + ("s are " if len(info["busiest_hours"]) > 1 else " is ")
                + ", ".join(h["label"] for h in info["busiest_hours"])
                + "."
                if info["busiest_hours"]
                else "You have no booked appointments on this date, so there is no busiest hour."
            )
        elif intent == "patients":
            result["message"] = (
                f'You will see {info["unique_patient_count"]} distinct booked patient(s) on {day.isoformat()}. Recorded conditions for those patients are shown below; one patient can have more than one condition.'
                if info["patient_mix"]
                else "There are no recorded conditions to summarise for your booked patients on this date. This does not imply that patients have no other conditions."
            )
        elif intent == "appointments":
            period = (
                "upcoming"
                if "upcoming" in text or "next" in text
                else "tomorrow" if "tomorrow" in text and not resolved_date else "today"
            )
            board = consultations.workspace(
                actor,
                period,
                (
                    day
                    if resolved_date and period != "upcoming"
                    else (
                        None
                        if period == "upcoming" or "today" in text or "tomorrow" in text
                        else selected_date
                    )
                ),
            )
            if period == "upcoming":
                result["brief"] = None
            result["appointments"] = [
                item
                for item in board["appointments"]
                if period != "upcoming" or item["ends_at"] > board["server_now"]
            ]
            result["message"] = (
                f'Here are {len(result["appointments"])} assigned {day.isoformat() if resolved_date and period != "upcoming" else period} appointment(s), ordered by appointment time. Only your schedule is included.'
            )
        else:
            result["message"] = (
                f'On {day.isoformat()}, you have {info["appointment_count"]} booked appointment(s) with {info["unique_patient_count"]} distinct patient(s). The recorded patient mix and busiest booked hour are shown below. Surgery planning is not tracked.'
            )
    audit(actor, "doctor_assistant", None)
    return result


@traced("chat.doctor")
def respond(actor, request):
    from . import chat_memory

    _doctor(actor)
    row, duplicate = None, None
    previous_intent, previous_date = request.previous_intent, request.previous_date
    if request.memory_version is not None:
        if request.date is None:
            deny("CHAT_MEMORY_CONTEXT_INVALID", 422)
        row, duplicate = chat_memory.prepare(
            actor,
            "doctor",
            request.date.isoformat(),
            request.memory_version,
            request.turn_id,
            request.message,
        )
        if row["turns"]:
            previous_intent = row["turns"][-1]["topic"]
            from datetime import date

            previous_date = date.fromisoformat(row["turns"][-1]["date"])
        if duplicate:
            from datetime import date

            result = answer(
                actor,
                request.message,
                date.fromisoformat(duplicate["date"]),
                duplicate["topic"],
                resolved_date=True,
            )
            result["memory"] = chat_memory.metadata(row)
            return result
    result = answer(
        actor, request.message, request.date, previous_intent, previous_date
    )
    result["memory"] = chat_memory.append(
        actor,
        "doctor",
        request.date.isoformat() if request.date else "",
        row,
        request.turn_id,
        request.message,
        result,
        request.date,
    )
    return result
