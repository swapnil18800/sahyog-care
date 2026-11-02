"""Document-scoped conversation and versioned general medicine education.

No generation, brand guessing, dose advice or patient-specific recommendations.
Client history supplies topic hints only; evidence is always re-read and authorised.
"""

from ..telemetry import traced
import re
from .document_intake import factual_answer

REFERENCE_VERSION = "2026-11-02"
MEDICINES = {
    "metformin": {
        "name": "Metformin",
        "about": "Metformin is used to lower blood sugar in type 2 diabetes.",
        "effects": "Reported common side effects include nausea or vomiting, diarrhoea, stomach pain, reduced appetite and changes in taste.",
        "url": "https://www.nhs.uk/medicines/metformin/",
    },
    "amlodipine": {
        "name": "Amlodipine",
        "about": "Amlodipine is a calcium-channel blocker used for high blood pressure and angina. It relaxes and widens blood vessels.",
        "effects": "Reported common side effects include swollen ankles, headache, dizziness, flushing and a noticeable heartbeat.",
        "url": "https://www.nhs.uk/medicines/amlodipine/",
    },
    "levothyroxine": {
        "name": "Levothyroxine",
        "about": "Levothyroxine is used for an underactive thyroid (hypothyroidism).",
        "effects": "Reported side effects include difficulty sleeping, headache, anxiety, sweating and hair loss. A doctor or pharmacist needs to assess suspected side effects; this chat cannot determine their cause or adjust treatment.",
        "url": "https://www.nhs.uk/medicines/levothyroxine/",
    },
    "cetirizine": {
        "name": "Cetirizine",
        "about": "Cetirizine is an antihistamine used to relieve allergy symptoms, such as hay fever and hives.",
        "effects": "Reported common side effects include sleepiness or tiredness, headache, dry mouth, nausea, dizziness and diarrhoea.",
        "url": "https://www.nhs.uk/medicines/cetirizine/about-cetirizine/",
        "effects_url": "https://www.nhs.uk/medicines/cetirizine/side-effects-of-cetirizine/",
    },
}
NAMES = re.compile(r"\b(?:" + "|".join(MEDICINES) + r")\b", re.I)
UNCLEAR = re.compile(r"unclear|illegible|unreadable|uncertain|\?", re.I)
EDUCATION = re.compile(
    r"\b(?:what (?:is|are)|what.*(?:for|does|do)|purpose|used for|uses|works?|explain|tell me about|side.?effects?|risks?)\b",
    re.I,
)
EFFECTS = re.compile(r"side.?effects?|risks?", re.I)
PERSONAL = re.compile(
    r"\b(?:should|can i|may i|can my|is it safe|safe for|suitable|allerg(?:ic|y) to|pregnan\w*|breastfeed\w*|interact\w*|together|combine|missed|forgot|overdose|too much|stop|start|continue|increase|decrease|switch|substitut\w*|recommend\w*|diagnos\w*|why (?:was|am|did|have) i|why.*(?:prescribed|given)|(?:i|my|i'm|i am|i've|i have|i feel)\b.*(?:rash|pain|dizz\w*|swell\w*|breath\w*|sick|vomit\w*|bleed\w*|faint\w*|symptom\w*|side.?effect\w*))\b",
    re.I,
)
DOSE = re.compile(
    r"\b(?:dose|dosage|how much|how many|how often|when.*take|how.*take|taking|take)\b",
    re.I,
)
WRITTEN = re.compile(
    r"\b(?:written|recorded|listed|printed|says?|document|prescription)\b", re.I
)
SOURCE_FACT = re.compile(
    r"\b(?:strength|name|listed|written|recorded|printed|summary|summari[sz]e|follow.?up|date|when|which)\b",
    re.I,
)


def result(
    action,
    answer=None,
    *,
    kind="prescription_fact",
    citations=None,
    names=None,
    references=None,
    suggestions=None,
):
    return {
        "action": action,
        "answer": answer,
        "kind": kind,
        "citations": citations or [],
        "medicine_names": names or [],
        "references": references or [],
        "suggested_questions": suggestions or [],
        "clinical_approved": False,
    }


def source_lines(document_id, pages):
    for page in pages:
        for match in re.finditer(r"[^\r\n]+", page["text"]):
            line = match.group().strip()
            if not line or len(line) > 500:
                continue
            start = match.start() + len(match.group()) - len(match.group().lstrip())
            yield {
                "document_id": document_id,
                "page": page["page"],
                "start": start,
                "end": start + len(line),
                "quote": line,
            }


def topic(question, available, previous=()):
    mentioned = list(dict.fromkeys(m.group().lower() for m in NAMES.finditer(question)))
    if mentioned:
        return [name for name in mentioned if name in available]
    ordinal = re.search(r"\b(first|second|third|fourth)\b", question, re.I)
    if ordinal:
        index = ("first", "second", "third", "fourth").index(ordinal.group().lower())
        return available[index : index + 1]
    if re.search(
        r"\b(?:it|its|that|this|the medicine|the tablet|more|side.?effects?)\b",
        question,
        re.I,
    ):
        return (
            list(previous)
            if len(previous) == 1
            else available if len(available) == 1 else []
        )
    return []


def available_medicines(lines):
    return list(
        dict.fromkeys(
            m.group().lower()
            for line in lines
            if not UNCLEAR.search(line["quote"])
            for m in NAMES.finditer(line["quote"])
        )
    )


def medicine_citations(lines, selected, question=None):
    """Keep split prescription fields attached to their visible medicine block."""
    out, active, page = [], False, None
    for line in lines:
        if line["page"] != page:
            active = False
            page = line["page"]
        names = {m.group().lower() for m in NAMES.finditer(line["quote"])}
        if names:
            active = bool(names.intersection(selected))
            if active:
                out.append(line)
        elif (
            active
            and question
            and re.match(
                r"(?:strength|timing|duration|form|dose|frequency|route)\s*:",
                line["quote"],
                re.I,
            )
        ):
            field = line["quote"].split(":", 1)[0].lower()
            wanted = (
                ("strength", "dose")
                if re.search(r"strength|dose|dosage", question, re.I)
                else (
                    ("timing", "frequency")
                    if re.search(r"timing|schedule|frequency|often", question, re.I)
                    else (
                        ("duration",)
                        if re.search(r"duration|how long", question, re.I)
                        else (
                            "strength",
                            "timing",
                            "duration",
                            "form",
                            "dose",
                            "frequency",
                            "route",
                        )
                    )
                )
            )
            if field in wanted:
                out.append(line)
        else:
            active = False
    return out[:8]


@traced("chat.build_prescription_reply")
def answer(document_id, question, pages, history=(), medicine_name=None):
    # A pasted question/answer never creates source evidence or a new medicine.
    lines = list(source_lines(document_id, pages))
    available = available_medicines(lines)
    explicit = list(dict.fromkeys(m.group().lower() for m in NAMES.finditer(question)))
    if (
        PERSONAL.search(question)
        or re.search(
            r"\b(?:for me|my child|my baby|i (?:am|have|feel|developed|noticed|experience)|i'm|i've|took|taken|extra|double)\b",
            question,
            re.I,
        )
        or (DOSE.search(question) and not WRITTEN.search(question))
    ):
        return result("clinician_handoff", kind="handoff")
    if any(name not in available for name in explicit):
        return result(
            "insufficient_evidence",
            "That medicine is not clearly identified in this prescription. Choose a medicine shown in this document or ask your pharmacist to confirm the name.",
            kind="clarification",
        )
    previous = (
        [medicine_name.lower()]
        if medicine_name and medicine_name.lower() in available
        else []
    )
    for turn in history:
        previous = topic(turn.question, available, previous)
    selected = topic(question, available, previous)
    educational = bool(EDUCATION.search(question)) and not bool(
        SOURCE_FACT.search(question)
    )
    # "What is metformin used for?" is general education, not a prescription quote.
    if re.search(
        r"\b(?:used for|purpose|side.?effects?|how.*works?)\b", question, re.I
    ):
        educational = True
    if (
        educational
        and not selected
        and re.search(r"\b(?:these|they|medicines|medications)\b", question, re.I)
    ):
        selected = available
    if not selected and (
        educational
        or re.search(r"\b(?:it|its|first|second|third|fourth)\b", question, re.I)
    ):
        return result(
            "clarification_needed",
            (
                "Which medicine in this prescription would you like to discuss? Please use its written generic name."
                if available
                else "This document does not clearly identify a medicine covered by this demo. General education currently covers Metformin, Amlodipine, Levothyroxine and Cetirizine; ask a pharmacist to confirm other or unclear medicines."
            ),
            kind="clarification",
            names=[MEDICINES[n]["name"] for n in available],
            suggestions=[f"Tell me about {MEDICINES[n]['name']}" for n in available],
        )
    if educational:
        effects = bool(EFFECTS.search(question))
        references, paragraphs = [], []
        for name in selected:
            medicine = MEDICINES[name]
            paragraphs.append(
                medicine["name"] + ": " + medicine["effects" if effects else "about"]
            )
            references.append(
                {
                    "title": "NHS: " + medicine["name"],
                    "url": (
                        medicine.get("effects_url", medicine["url"])
                        if effects
                        else medicine["url"]
                    ),
                    "checked_on": REFERENCE_VERSION,
                }
            )
        paragraphs.append(
            "General ingredient information. Your doctor or pharmacist can explain your own prescription, product-specific risks and any symptoms. Side-effect lists are incomplete."
        )
        citations = medicine_citations(lines, selected)
        return result(
            "answer_with_references",
            "\n\n".join(paragraphs),
            kind="general_education",
            citations=citations,
            names=[MEDICINES[n]["name"] for n in selected],
            references=references,
            suggestions=[
                f"What {'is it used for' if effects else 'are its common side effects'}?",
                f"What strength is written for {MEDICINES[selected[0]]['name']}?",
            ],
        )
    if selected:
        citations = medicine_citations(lines, selected, question)
        return result(
            "answer_with_citations",
            "The selected prescription records:\n"
            + "\n".join(c["quote"] for c in citations),
            citations=citations,
            names=[MEDICINES[n]["name"] for n in selected],
            suggestions=[
                f"Tell me about {MEDICINES[selected[0]]['name']}",
                "What are its common side effects?",
            ],
        )
    return factual_answer(document_id, question, pages)
