"""Source-informed demo navigation, not clinical triage or a diagnosis.

Only pattern enums live in bounded process memory. Tokens expire on restart or
in 15 minutes. A patient's answers are reports, never medical clearance.
"""

import re
import secrets
import time
from threading import Lock

TTL = 900
CAPACITY = 1000
_lock = Lock()
_episodes = {}
SOURCES = {
    "general": {
        "title": "NHS: tiredness and fatigue",
        "url": "https://www.nhs.uk/symptoms/tiredness-and-fatigue/",
    },
    "headache": {
        "title": "NHS: headaches",
        "url": "https://www.nhs.uk/symptoms/headaches/",
    },
    "cold": {
        "title": "NHS: common cold",
        "url": "https://www.nhs.uk/conditions/common-cold/",
    },
    "allergy": {
        "title": "NHS: allergic rhinitis",
        "url": "https://www.nhs.uk/conditions/allergic-rhinitis/",
    },
    "diabetes": {
        "title": "NIDDK: managing diabetes",
        "url": "https://www.niddk.nih.gov/health-information/diabetes/overview/managing-diabetes",
    },
    "thyroid": {
        "title": "NIDDK: hypothyroidism",
        "url": "https://www.niddk.nih.gov/health-information/endocrine-diseases/hypothyroidism",
    },
    "hypertension": {
        "title": "NHLBI: high blood pressure",
        "url": "https://www.nhlbi.nih.gov/health/high-blood-pressure",
    },
}
CONCERNS = [
    "Chest pain or pressure; trouble breathing; swollen lips, tongue or throat",
    "Fainting, confusion, a seizure, or difficulty waking",
    "Sudden weakness, face drooping, speech or vision changes",
    "Severe or sudden pain, heavy bleeding, poisoning or overdose",
    "Sudden extremely painful headache; headache after head injury; very high fever or stiff neck with headache",
    "Immediate danger, or thoughts of harming yourself",
]
NEGATION = re.compile(r"\b(?:no|not|without|deny|denies|denying)\b(?:\W+\w+){0,4}\W*$")


def urgent_status(text, expression):
    matches = list(expression.finditer(text))
    if not matches:
        return None
    # A negation is not clearance: it causes clarification. Every affirmative
    # match still dominates, including a later clause after 'but'.
    for match in matches:
        prefix = re.split(r"[.;!?]|\b(?:but|however)\b", text[: match.start()])[-1]
        if not NEGATION.search(prefix[-70:]):
            return "affirmative"
    return "negated"


# Deliberately narrow language coverage: a recognized keyword mixed with an
# unknown complaint never becomes a routine option. Unknown wording abstains.
SUPPORTED_WORDS = set(
    """i me my keep having suffering experiencing continuous persistent have has am is are been feel feeling feels a an the and or but only with for since to in at on of from please can could would you help find book doctor appointment need want some very bit little mild common headache headaches cold cough coughing runny blocked nose nasal sneezing sneeze sneezes itchy eyes eye recurring recurrent seasonal allergy allergies tired tiredness fatigue low energy general medicine follow up followup check checkup review routine known diagnosed existing diabetes diabetic thyroid hypothyroid hypothyroidism hypertension high blood pressure condition today yesterday days day weeks week months month one two three four five six seven eight nine ten no not without any symptoms symptom morning evening every spring again regularly myself adult pune hyderabad""".split()
)


def pattern(text):
    words = re.findall(r"[^\W\d_]+", text)
    if any(word not in SUPPORTED_WORDS for word in words):
        return None
    if re.search(r"\b(?:no|not|without|deny|denies)\b", text):
        return None
    if re.search(
        r"\b(?:pregnan\w*|immunocompromised|chemotherapy|child|baby|toddler)\b", text
    ):
        return None
    # New symptoms accompanying an established condition still need assessment;
    # the known-condition branch is only an explicit follow-up request.
    if re.search(
        r"\b(?:follow[ -]?up|check[ -]?up|review|routine)\b", text
    ) and re.search(r"\b(?:known|diagnosed|my|have|existing)\b", text):
        if not re.search(
            r"\b(?:new|pain|fever|vomit\w*|dizz\w*|numb\w*|weak\w*|thirst\w*|urina\w*|cough\w*|cold|sneez\w*|runny|fatigue|tired\w*)\b",
            text,
        ):
            for key, expression in [
                ("diabetes", r"\bdiabet\w*"),
                ("thyroid", r"\b(?:thyroid|hypothyroid)\w*"),
                ("hypertension", r"\b(?:hypertension|high blood pressure)\b"),
            ]:
                if re.search(expression, text):
                    return key
    if re.search(
        r"\b(?:pain\w*|rash\w*|fever\w*|dizz\w*|nause\w*|vomit\w*|numb\w*|weak\w*|diabet\w*|thyroid\w*|hypothyroid\w*|hypertens\w*|blood pressure|blood sugar|wors\w*|sudden|severe)\b",
        text,
    ):
        return None
    if re.search(r"\bheadaches?\b", text):
        return "headache"
    if re.search(r"\b(?:fatigue|tired\w*|low energy)\b", text):
        return "general"
    if re.search(r"\b(?:sneez\w*|runny nose|blocked nose|itchy (?:nose|eyes))\b", text):
        return (
            "allergy"
            if re.search(
                r"\b(?:recurr\w*|seasonal|allerg\w*|every spring|itchy)\b", text
            )
            else "cold"
        )
    if re.search(r"\b(?:cold|mild cough|cough)\b", text):
        return "cold"
    if re.search(r"\b(?:fatigue|tired\w*|low energy)\b", text):
        return "general"
    return None


def create(kind, assessment=None):
    now = time.monotonic()
    with _lock:
        for token in list(_episodes):
            if _episodes[token]["expires"] <= now:
                del _episodes[token]
        if len(_episodes) >= CAPACITY:
            del _episodes[next(iter(_episodes))]
        token = secrets.token_urlsafe(32)
        _episodes[token] = {"kind": kind, "screened": False, "expires": now + TTL}
        if assessment is not None:
            _episodes[token]["assessment"] = assessment
        return token


def lookup(token):
    with _lock:
        item = _episodes.get(token)
        return dict(item) if item and item["expires"] > time.monotonic() else None


def complete(token):
    with _lock:
        item = _episodes.get(token)
        if not item or item["expires"] <= time.monotonic():
            return False
        item["screened"] = True
        return True


def revoke(token):
    with _lock:
        _episodes.pop(token, None)


def specialties(kind):
    specific = {
        "allergy": "Allergy and immunology",
        "diabetes": "Endocrinology",
        "thyroid": "Endocrinology",
        "hypertension": "Cardiology",
    }.get(kind)
    return ["Internal medicine", specific] if specific else ["Internal medicine"]


def screening(token):
    return {
        "token": token,
        "question": "Are any of these urgent concerns present now? If yes, call 112 instead of booking.",
        "concerns": CONCERNS,
        "scope_question": "Is this appointment for an adult aged 18 or over?",
        "complex_question": "Is the person pregnant, immunocompromised, rapidly getting worse, or having new symptoms with a major ongoing condition (such as diabetes, heart, lung or kidney disease)?",
    }
