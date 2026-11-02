"""Typed public booking choices; no private patient context or executable UI."""

from datetime import date as CalendarDate, datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class MiaScreeningAnswers(BaseModel):
    model_config = ConfigDict(extra="forbid")
    urgent: Literal["yes", "no", "unsure"]
    adult: Literal["yes", "no", "unsure"]
    complex_context: Literal["yes", "no", "unsure"]


class MiaScreening(BaseModel):
    token: str
    question: str
    concerns: list[str]
    scope_question: str
    complex_question: str


class MiaMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(default="", max_length=2000)
    city: str | None = Field(default=None, max_length=40)
    specialty: str | None = Field(default=None, max_length=80)
    doctor_id: str | None = Field(default=None, max_length=80)
    date: CalendarDate | None = None
    slot_id: str | None = Field(default=None, max_length=80)
    navigation_token: str | None = Field(default=None, max_length=100)
    screening_token: str | None = Field(default=None, max_length=100)
    screening_answers: MiaScreeningAnswers | None = None


class MiaSpecialty(BaseModel):
    value: str
    label: str


class MiaDoctor(BaseModel):
    id: str
    display_name: str
    specialty: str
    city: str
    clinic_name: str


class MiaSlot(BaseModel):
    id: str
    doctor_id: str
    clinic_id: str
    starts_at: datetime
    ends_at: datetime


class MiaBooking(BaseModel):
    doctor_id: str
    doctor_name: str
    specialty: str
    city: str
    clinic_name: str
    slot_id: str
    starts_at: datetime
    ends_at: datetime


class MiaSource(BaseModel):
    title: str
    url: str


class MiaContext(BaseModel):
    navigation_token: str | None = None
    city: str | None = None
    specialty: str | None = None
    doctor_id: str | None = None
    date: CalendarDate | None = None
    slot_id: str | None = None


class MiaAssessment(BaseModel):
    mode: Literal["deterministic", "jev", "unavailable"]
    model: str | None = None
    urgency: Literal[
        "emergency",
        "prompt_assessment",
        "routine_candidate",
        "insufficient",
        "not_assessed",
    ] = "not_assessed"
    scope: Literal[
        "general",
        "allergy",
        "diabetes_followup",
        "thyroid_followup",
        "hypertension_followup",
        "unsupported",
    ] = "unsupported"

    reason_code: str | None = Field(default=None, max_length=80)


class MiaModeration(BaseModel):
    action: Literal["allow", "block", "handoff", "unavailable"]
    code: str
    mode: Literal["deterministic", "jev", "unavailable"]
    model_called: bool = False
    model: str | None = None


class MiaResponse(BaseModel):
    action: Literal[
        "clarify",
        "check_symptoms",
        "choose_city",
        "choose_specialty",
        "choose_doctor",
        "choose_slot",
        "review",
        "handoff",
        "emergency",
        "boundary",
    ]
    message: str
    screening: MiaScreening | None = None
    navigation_token: str | None = None
    context: MiaContext = Field(default_factory=MiaContext)
    city: str | None = None
    specialty: str | None = None
    doctor_id: str | None = None
    date: CalendarDate | None = None
    cities: list[str] = Field(default_factory=list)
    specialties: list[MiaSpecialty] = Field(default_factory=list)
    doctors: list[MiaDoctor] = Field(default_factory=list)
    slots: list[MiaSlot] = Field(default_factory=list)
    booking: MiaBooking | None = None
    call112: bool = False
    emergency_url: Literal["tel:112"] | None = None
    sources: list[MiaSource] = Field(default_factory=list)
    clinical_approved: Literal[False] = False
    model_called: bool = False
    assessment: MiaAssessment | None = None
    moderation: MiaModeration | None = None
