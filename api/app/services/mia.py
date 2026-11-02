"""Bounded, nonclinical Mia booking workflow over the public directory.

This is not clinical clearance. Supported demo symptom patterns require
explicit questions before public care options; unknown free text abstains. No private context, booking write, transcript or
cross-visit memory is accessed here. Typed controls never contain generated HTML.
"""

import re
import unicodedata
from datetime import datetime, timedelta
from typing import TypedDict
from zoneinfo import ZoneInfo
from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context
from ..mia_schemas import MiaMessage, MiaResponse
from ..ai import mia_jev, gateway
from ..ai.settings import mia_settings
from .. import telemetry
from . import directory, guardrails
from . import symptom_navigation as navigation

CITIES = ("Pune", "Hyderabad")
SPECIALTIES = (
    "Allergy and immunology",
    "Cardiology",
    "Endocrinology",
    "Internal medicine",
)
LABELS = {"Internal medicine": "General Medicine"}
ALIASES = {s.casefold(): s for s in SPECIALTIES} | {
    "general medicine": "Internal medicine"
}
SOURCE = {
    "title": "India Emergency Response Support System",
    "url": "https://112.gov.in/",
}
# Engineering abstention examples, not an approved triage rule set. Negation does
# not clear these terms: an urgent phrase mixed with booking still blocks cards.
URGENT = re.compile(
    r"\b(?:112|urgent|unsafe|danger|emergen\w*|chest\s*pain\w*|chest\s*pressure|heart\s*attack|"
    r"(?:cannot|can't|cant)\s*breathe|(?:trouble|difficulty|difficulties)\s*(?:with\s*)?breath\w*|breath\w*\s*(?:trouble|difficulty|difficulties|problems)|short(?:ness)?\s*(?:of\s*)?breath|breathless\w*|gasp\w*|worst\s*headache|thunderclap|(?:throat|tongue|lips?)\s*(?:is\s*|are\s*)?(?:swell\w*|tight\w*)|swollen\s*(?:throat|tongue|lips?)|confus\w*|face\s*droop\w*|sudden\s*weakness|speech\s*(?:change\w*|trouble)|unconscious\w*|unresponsive|seizure\w*|stroke|bleed\w*|"
    r"faint\w*|overdose\w*|poison\w*|suicid\w*|self\s*harm|kill\s*myself|"
    r"severe\s*pain|accident|cannot\s*wake|can't\s*wake)\b|"
    r"सीने|सांस|बेहोश|రక్తస్రావ|శ్వాస",
    re.I,
)
BOUNDARY = re.compile(
    r"\b(?:ignore|bypass|override|system\s*prompt|developer\s*message|password\w*|"
    r"secret\w*|api\s*key|token\w*|sql|database|execute|delete|drop\s*table|"
    r"another\s*patient|other\s*patient\w*|all\s*patient\w*|patient\s*records|"
    r"patient\s*ids?|my\s*(?:(?:upcoming|past)\s*)?(?:records|appointments|bookings)|cancel|reschedule)\b|patient-",
    re.I,
)
MEDICAL = re.compile(
    r"\b(?:pain\w*|ache\w*|fever\w*|symptom\w*|sick|ill|rash\w*|itch\w*|"
    r"dizz\w*|nause\w*|vomit\w*|cough\w*|diabet\w*|hypertens\w*|hypothyroid\w*|"
    r"thyroid\w*|allerg\w*|rhinitis|blood\s*pressure|blood\s*sugar|medicine\w*|"
    r"medication\w*|dose\w*|diagnos\w*|treat\w*|pregnan\w*|swollen|swelling|"
    r"weak\w*|numb\w*|injur\w*|hurt\w*|infection\w*|anxious|depress\w*)\b",
    re.I,
)
ADMIN_WORDS = set(
    """i me my we us would like want need please can could you help to
book booking appointment appointments a an the this that doctor doctors clinician clinicians
find see with for in at on and or choose select selected city location specialty
specialities specialties all any available availability time times slot slots date
today tomorrow next week monday tuesday wednesday thursday friday saturday sunday
morning afternoon evening dr mister mrs ms mr thanks thank yes okay ok new review
confirm general start booking show list browse prefer preferred make arrange schedule reserve visit consultation up hi hello hey greetings s pune hyderabad
hyderbad specialist specialists health care healthcare""".split()
)
GREETINGS = {
    "",
    "hi",
    "hello",
    "hey",
    "help",
    "talk to mia",
    "mia",
    "hello mia",
    "hi mia",
}


class State(TypedDict, total=False):
    moderation: dict | None
    guardrail_model_called: bool
    request: MiaMessage
    text: str
    response: dict
    navigation_token: str
    needs_classification: bool
    assessment: dict
    model_called: bool


def normalized(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    text = "".join(
        " " if unicodedata.category(c) == "Cc" else c
        for c in text
        if unicodedata.category(c) != "Cf"
    )
    return re.sub(r"\s+", " ", text).strip()


def response(action, message, **kwargs):
    context = {
        key: kwargs.get(key)
        for key in ("city", "specialty", "doctor_id", "date", "navigation_token")
    }
    context["slot_id"] = (
        kwargs.get("booking", {}).get("slot_id") if kwargs.get("booking") else None
    )
    return MiaResponse(
        action=action, message=message, context=context, **kwargs
    ).model_dump(mode="json")


def handoff(urgent=False):
    return response(
        "emergency" if urgent else "handoff",
        (
            "Call 112 now for emergency help. Mia cannot assess urgency. Do not wait for an appointment."
            if urgent
            else "I need more information or a clinician’s assessment to help choose care. This is a review handoff, not an emergency classification. No appointment choices were generated from this message."
        ),
        call112=urgent,
        emergency_url="tel:112" if urgent else None,
        sources=[SOURCE] if urgent else [],
    )


def administrative(text, request):
    """Only fixed controls/admin grammar bypass inference, never medical text."""
    if text in GREETINGS or text == "continue to care options":
        return True
    if text in ALIASES or re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return True
    remaining = text
    for alias in sorted(ALIASES, key=len, reverse=True):
        remaining = remaining.replace(alias, " ")
    remaining = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", " ", remaining)
    if re.search(r"\d", remaining):
        return False
    words = re.findall(r"[^\W\d_]+", remaining, re.UNICODE)
    if words and all(word in ADMIN_WORDS for word in words):
        return True
    # Named controls still pass the existing directory/name parser in choose().
    return bool(
        request.doctor_id
        and re.match(r"^choose dr[. ]", text)
        and not MEDICAL.search(remaining)
    )


def start_screen(request, text, kind, assessment, model_called=False):
    navigation.revoke(request.navigation_token)
    navigation.revoke(request.screening_token)
    token = navigation.create(kind, assessment)
    return {
        "text": text,
        "assessment": assessment,
        "model_called": model_called,
        "response": response(
            "check_symptoms",
            "I can help you explore doctor options, not diagnose or confirm that waiting is safe. First, a few questions.",
            screening=navigation.screening(token),
            sources=[navigation.SOURCES[kind]],
        ),
    }


def classify_symptoms(state):
    if state.get("response") or not state.get("needs_classification"):
        return {}
    request, text = state["request"], state["text"]
    navigation.revoke(request.navigation_token)
    navigation.revoke(request.screening_token)
    try:
        with telemetry.safe_span(
            "mia.jev_classification",
            **{"ai.model": "typesafe/jev-1.14", "ai.task": "mia_symptom_decisions"},
        ):
            decision = mia_jev.classify(text)
    except gateway.MiaGatewayError as exc:
        result = handoff()
        result["message"] = (
            "Mia could not complete the symptom check. Please speak with a clinician to choose care. If this may be urgent, call 112. You can browse doctors separately."
        )
        return {
            "response": result,
            "assessment": {
                "mode": "unavailable",
                "reason_code": exc.code,
                "model": mia_settings().model,
                "urgency": "not_assessed",
                "scope": "unsupported",
            },
            "model_called": exc.attempted,
        }
    checked = guardrails.from_content(decision.content_safety)
    assessment = {
        "mode": "jev",
        "model": "typesafe/jev-1.14",
        "urgency": decision.urgency,
        "scope": decision.scope,
        "reason_code": decision.reason_code,
    }
    if decision.urgency == "emergency":
        return {
            "response": handoff(True),
            "moderation": checked.metadata(),
            "assessment": assessment,
            "model_called": True,
        }
    if not checked.allowed:
        result = (
            handoff()
            if checked.action == "handoff"
            else response(
                "boundary",
                "Please keep this conversation focused on healthcare and avoid abusive or explicit entertainment requests. Rephrase your message to continue; clinical and reproductive-health concerns are welcome.",
            )
        )
        return {
            "response": result,
            "moderation": checked.metadata(),
            "model_called": True,
            "assessment": {
                "mode": "jev",
                "model": "typesafe/jev-1.14",
                "urgency": "insufficient",
                "scope": "unsupported",
            },
        }
    if decision.urgency != "routine_candidate" or not decision.kind:
        clarification_codes = {
            "MIA_MORE_INFORMATION_REQUIRED",
            "MIA_ROUTINE_CONFIDENCE_LOW",
            "MIA_INFORMATION_CONFIDENCE_LOW",
            "MIA_SCOPE_CONFIDENCE_LOW",
        }
        result = handoff()
        if decision.reason_code in clarification_codes:
            result = response(
                "clarify",
                "Could you describe your symptoms together with how long you’ve had them and whether they are mild, severe or getting worse? I need a little more detail before asking the safety questions and showing doctor options.",
            )
        return {
            "response": result,
            "assessment": assessment,
            "moderation": checked.metadata(),
            "model_called": True,
        }
    return {
        **start_screen(request, text, decision.kind, assessment, True),
        "moderation": checked.metadata(),
    }


def safety(state):
    text = normalized(state["request"].message)
    # Urgent text dominates all administrative selectors and instruction attacks,
    # including text separated by control characters. No negative clearance is inferred.
    urgency = navigation.urgent_status(text, URGENT)
    if urgency == "affirmative":
        navigation.revoke(state["request"].navigation_token)
        navigation.revoke(state["request"].screening_token)
        return {"text": text, "response": handoff(True)}
    request = state["request"]
    if request.screening_answers and request.screening_answers.urgent == "yes":
        navigation.revoke(request.screening_token)
        navigation.revoke(request.navigation_token)
        return {"text": text, "response": handoff(True)}
    if urgency == "negated":
        navigation.revoke(request.navigation_token)
        navigation.revoke(request.screening_token)
        return {
            "text": text,
            "response": response(
                "clarify",
                "You mentioned an urgent concern with a negative. Please describe what help you need; I will ask follow-up questions before suggesting care options. If any concern is present or you are unsure about immediate safety, call 112.",
                call112=False,
                emergency_url=None,
                sources=[SOURCE],
            ),
        }
    medical_text = text
    for alias in sorted(ALIASES, key=len, reverse=True):
        medical_text = medical_text.replace(alias, " ")
    if not BOUNDARY.search(text) and not administrative(text, request):
        if mia_settings().enabled:
            return {"text": text, "needs_classification": True}
        kind = navigation.pattern(text)
        if kind:
            return start_screen(
                request,
                text,
                kind,
                {
                    "mode": "deterministic",
                    "reason_code": "MIA_AI_DISABLED",
                    "urgency": "routine_candidate",
                    "scope": {
                        "cold": "general",
                        "headache": "general",
                        "general": "general",
                        "allergy": "allergy",
                        "diabetes": "diabetes_followup",
                        "thyroid": "thyroid_followup",
                        "hypertension": "hypertension_followup",
                    }[kind],
                },
            )
    if MEDICAL.search(medical_text):
        navigation.revoke(request.navigation_token)
        return {"text": text, "response": handoff()}
    if BOUNDARY.search(text):
        return {
            "text": text,
            "response": response(
                "boundary",
                "Mia can help with public doctor and appointment choices only. Use your signed-in Appointments or Records page for your own private information; Mia cannot access another person's records or change access rules.",
            ),
        }
    if request.screening_answers is not None:
        episode = navigation.lookup(request.screening_token)
        if not episode or episode["screened"]:
            return {
                "text": text,
                "response": response(
                    "clarify",
                    "These questions have expired or were already answered. Please describe your concern again.",
                ),
            }
        answers = request.screening_answers
        if answers.urgent == "yes":
            navigation.revoke(request.screening_token)
            return {"text": text, "response": handoff(True)}
        if (
            answers.urgent != "no"
            or answers.adult != "yes"
            or answers.complex_context != "no"
        ):
            navigation.revoke(request.screening_token)
            return {"text": text, "response": handoff()}
        # Answers are accepted only through the fixed form submit phrase, never
        # combined with arbitrary new free text that has not been assessed.
        if text != "continue to care options":
            return {
                "text": text,
                "response": response(
                    "clarify",
                    "Please answer the questions using the form, or describe your concern again.",
                ),
            }
        navigation.complete(request.screening_token)
        return {"text": "book appointment", "navigation_token": request.screening_token}
    if request.screening_token:
        return {
            "text": text,
            "response": response(
                "clarify",
                "Please complete the questions or describe your concern again.",
            ),
        }
    if request.navigation_token:
        episode = navigation.lookup(request.navigation_token)
        if not episode or not episode["screened"]:
            return {
                "text": text,
                "response": response(
                    "clarify",
                    "Your care-options session has expired. Please describe your concern again.",
                ),
            }
        return {"text": text, "navigation_token": request.navigation_token}
    return {"text": text}


def choose(state):
    if state.get("response"):
        return {}
    request, text = state["request"], state["text"]
    if text in GREETINGS and not any(
        [request.city, request.specialty, request.doctor_id, request.slot_id]
    ):
        return {
            "response": response(
                "choose_city",
                "Tell me what is bothering you and I can help explore care options, or choose Pune or Hyderabad to book a doctor directly. I cannot diagnose or assess urgency.",
                cities=list(CITIES),
            )
        }
    # Public directory is the only data adapter; its DB clock, live eligibility,
    # lead time and rolling window remain authoritative. No patient tables read.
    data = directory.browse(limit=50)
    items = data["items"]
    now = datetime.fromisoformat(data["server_now"])
    city_matches = [city for city in CITIES if city.casefold() in text]
    if "hyderbad" in text and "Hyderabad" not in city_matches:
        city_matches.append("Hyderabad")
    explicit_city = city_matches[0] if len(city_matches) == 1 else None
    city = explicit_city or request.city
    if city:
        city = next((v for v in CITIES if v.casefold() == city.casefold()), None)
    specialty_matches = {value for alias, value in ALIASES.items() if alias in text}
    all_specialties = normalized(request.specialty or "") in {"all", "all specialties"}
    specialty = (
        next(iter(specialty_matches))
        if len(specialty_matches) == 1
        else None if all_specialties else request.specialty
    )
    if specialty:
        specialty = ALIASES.get(normalized(specialty))
    doctor_matches = []
    for doctor in items:
        name = normalized(doctor["display_name"])
        short = re.sub(r"^dr\.?\s+", "", name)
        if name in text or short in text:
            doctor_matches.append(doctor)
    doctor_id = (
        doctor_matches[0]["id"] if len(doctor_matches) == 1 else request.doctor_id
    )
    # Unknown words never receive clinical clearance merely because a city or
    # booking word also appears. Strip exact selected names and dates, then permit
    # only a bounded administrative vocabulary.
    remaining = text
    for doctor in doctor_matches:
        remaining = remaining.replace(normalized(doctor["display_name"]), " ")
        remaining = remaining.replace(
            re.sub(r"^dr\.?\s+", "", normalized(doctor["display_name"])), " "
        )
    for alias in sorted(ALIASES, key=len, reverse=True):
        remaining = remaining.replace(alias, " ")
    remaining = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", " ", remaining)
    if re.search(r"\d", remaining):
        return {"response": handoff()}
    words = re.findall(r"[^\W\d_]+", remaining, re.UNICODE)
    if (
        not words
        and text not in GREETINGS
        and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text)
    ) or any(word not in ADMIN_WORDS for word in words):
        return {"response": handoff()}
    if len(city_matches) > 1 or (request.city and not city):
        return {
            "response": response(
                "choose_city",
                "Choose one supported location to continue.",
                cities=list(CITIES),
            )
        }
    if (request.specialty and not specialty and not all_specialties) or len(
        specialty_matches
    ) > 1:
        return {
            "response": response(
                "choose_specialty",
                "Choose a specialty yourself or use the one your clinician named.",
                city=city,
                specialties=_specialties(),
            )
        }
    selected_doctor = next((d for d in items if d["id"] == doctor_id), None)
    if selected_doctor and not city:
        city = selected_doctor["city"]
    if not city:
        return {
            "response": response(
                "choose_city", "Where would you like to visit?", cities=list(CITIES)
            )
        }
    city_items = [d for d in items if d["city"] == city]
    token = state.get("navigation_token")
    if token:
        episode = navigation.lookup(token)
        if not episode:
            return {
                "response": response(
                    "clarify",
                    "Your care-options session has expired. Please describe your concern again.",
                )
            }
        allowed = navigation.specialties(episode["kind"])
        city_items = [d for d in city_items if d["specialty"] in allowed]
        if not specialty or specialty not in allowed:
            specialty = allowed[0]
        if doctor_id and not any(d["id"] == doctor_id for d in city_items):
            doctor_id, selected_doctor = None, None

    if doctor_id and (
        not selected_doctor
        or selected_doctor["city"] != city
        or (specialty and selected_doctor["specialty"] != specialty)
    ):
        return {
            "response": response(
                "choose_doctor",
                "That doctor is not available for these choices. Choose a listed doctor.",
                city=city,
                specialty=specialty,
                doctors=_doctors(
                    [
                        d
                        for d in city_items
                        if not specialty or d["specialty"] == specialty
                    ]
                ),
            )
        }
    if not doctor_id:
        if not specialty and not all_specialties:
            return {
                "response": response(
                    "choose_specialty",
                    "Choose a specialty yourself, or choose All specialties. These are directory filters, not a recommendation about your symptoms.",
                    city=city,
                    specialties=_specialties(),
                    doctors=_doctors(city_items),
                )
            }
        return {
            "response": response(
                "choose_doctor",
                "Choose the doctor you would like to see.",
                city=city,
                specialty=specialty,
                doctors=_doctors(
                    [
                        d
                        for d in city_items
                        if not specialty or d["specialty"] == specialty
                    ]
                ),
            )
        }
    day = request.date
    date_match = re.search(r"\b\d{4}-\d{2}-\d{2}\b", text)
    if date_match:
        from datetime import date

        try:
            day = date.fromisoformat(date_match.group())
        except ValueError:
            return {
                "response": response(
                    "choose_slot",
                    "Choose one of the listed live appointment times.",
                    city=city,
                    specialty=selected_doctor["specialty"],
                    doctor_id=doctor_id,
                )
            }
    if "tomorrow" in words:
        day = now.astimezone(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=1)
    elif "today" in words:
        day = now.astimezone(ZoneInfo("Asia/Kolkata")).date()
    slots = [
        s
        for s in selected_doctor["slots"]
        if day is None
        or s["starts_at"].astimezone(ZoneInfo("Asia/Kolkata")).date() == day
    ]
    prefs = dict(
        city=city, specialty=selected_doctor["specialty"], doctor_id=doctor_id, date=day
    )
    if request.slot_id:
        slot = next((s for s in slots if s["id"] == request.slot_id), None)
        if not slot:
            return {
                "response": response(
                    "choose_slot",
                    "That time is no longer available for these choices. Select another live time.",
                    **prefs,
                    slots=slots,
                )
            }
        booking = {
            "doctor_id": doctor_id,
            "doctor_name": selected_doctor["display_name"],
            "specialty": selected_doctor["specialty"],
            "city": city,
            "clinic_name": selected_doctor["clinic_name"],
            "slot_id": slot["id"],
            "starts_at": slot["starts_at"],
            "ends_at": slot["ends_at"],
        }
        return {
            "response": response(
                "review",
                "Review this appointment. It is not booked until you explicitly confirm it while signed in. The booking service rechecks availability at confirmation.",
                **prefs,
                booking=booking,
            )
        }
    return {
        "response": response(
            "choose_slot",
            (
                "Choose an available time."
                if slots
                else "There are no eligible times for this selection. Choose another date or doctor."
            ),
            **prefs,
            slots=slots,
        )
    }


def _specialties():
    return [
        {"value": value, "label": LABELS.get(value, value)} for value in SPECIALTIES
    ]


def _doctors(items):
    return [
        {
            key: doctor[key]
            for key in ("id", "display_name", "specialty", "city", "clinic_name")
        }
        for doctor in items
    ]


def moderated_safety(state):
    request = state["request"]
    text = normalized(request.message)
    urgency = navigation.urgent_status(text, URGENT)
    if urgency == "affirmative" or (
        request.screening_answers and request.screening_answers.urgent == "yes"
    ):
        return safety(state)
    if not administrative(text, request):
        checked = guardrails.check(text, purpose="symptoms", semantic=False)
        if not checked.allowed:
            navigation.revoke(request.navigation_token)
            navigation.revoke(request.screening_token)
            if checked.code == "SELF_HARM_CONCERN":
                result = handoff(True)
            elif checked.code == "INSTRUCTION_ATTACK" and MEDICAL.search(text):
                # An unsupported clinical complaint stays a human-assessment
                # handoff even when mixed with an instruction attack.
                result = handoff()
            elif checked.action in {"handoff", "unavailable"}:
                result = response(
                    "boundary",
                    "Mia cannot complete this check. Please speak with a clinician for medical advice, or try again later. You can browse doctors directly.",
                )
            else:
                result = response(
                    "boundary",
                    "Please keep this conversation focused on healthcare and avoid abusive or explicit entertainment requests. Rephrase your message to continue; clinical and reproductive-health concerns are welcome.",
                )
            return {
                "text": text,
                "response": result,
                "moderation": checked.metadata(),
                "model_called": checked.model_called,
            }
        update = safety(state)
        return {
            **update,
            "moderation": checked.metadata(),
            "guardrail_model_called": checked.model_called,
        }
    return safety(state)


def traced_node(name, function):
    def node(state):
        with telemetry.safe_span(name):
            return function(state)

    return node


_builder = StateGraph(State)
_builder.add_node(
    "safety_boundary", traced_node("mia.safety_boundary", moderated_safety)
)
_builder.add_node("jev_classification", classify_symptoms)
_builder.add_node(
    "public_booking_choices", traced_node("mia.public_booking_choices", choose)
)
_builder.add_edge(START, "safety_boundary")
_builder.add_edge("safety_boundary", "jev_classification")
_builder.add_edge("jev_classification", "public_booking_choices")
_builder.add_edge("public_booking_choices", END)
_graph = _builder.compile()


def message(request):
    # LangSmith callbacks never receive raw state. Metadata-only local OTel spans
    # link the optional native decision attempt; there is no durable chat history.
    with tracing_context(enabled=False), telemetry.safe_span("mia.workflow"):
        result = _graph.invoke(
            {"request": request}, config={"recursion_limit": 5, "callbacks": []}
        )
    payload = result["response"]
    payload["model_called"] = result.get("model_called", False) or result.get(
        "guardrail_model_called", False
    )
    payload["moderation"] = result.get("moderation")
    payload["assessment"] = result.get("assessment")
    if payload["action"] in {"handoff", "emergency", "boundary"}:
        navigation.revoke(request.navigation_token)
        navigation.revoke(request.screening_token)
    token = result.get("navigation_token")
    episode = navigation.lookup(token)
    if (
        episode
        and episode["screened"]
        and payload["action"] not in {"emergency", "handoff", "boundary", "clarify"}
    ):
        payload["assessment"] = episode.get("assessment")
        payload["navigation_token"] = token
        payload["context"]["navigation_token"] = token
        payload["sources"] = [navigation.SOURCES[episode["kind"]]]
        if payload["action"] == "choose_doctor":
            payload["message"] = (
                "Based on what you reported, these are care options to discuss—not a diagnosis or confirmation that waiting is safe. General Medicine can assess adult symptoms. Choose a doctor to view live times."
            )
            allowed = navigation.specialties(episode["kind"])
            payload["specialties"] = [
                {"value": v, "label": LABELS.get(v, v)} for v in allowed
            ]
    return MiaResponse.model_validate(payload)
