from datetime import date as CalendarDate, datetime
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Booking(Input):
    patient_id: str = Field(
        pattern=r"^patient-(?:\d{3}|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})$"
    )
    slot_id: str = Field(max_length=80)
    idempotency_key: str = Field(min_length=8, max_length=100)
    front_desk_override: bool = False


class Question(Input):
    document_id: str = Field(max_length=100)
    question: str = Field(min_length=1, max_length=500)


class UploadIntent(Input):
    patient_id: str
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    size_bytes: int = Field(gt=0, le=20_000_000)
    mime: Literal["application/pdf"]


class NoteAction(Input):
    action: Literal["edit", "reject", "simulate_sign"]
    expected_version: int = Field(ge=1)
    soap_edits: dict[str, str] = Field(default_factory=dict)


class Draft(Input):
    scenario: Literal["linked", "patient_stated", "ambiguous"] = "linked"


class Symptom(Input):
    patient_id: str
    text: str = Field(min_length=1, max_length=1000)
    authored_concern: bool = False


class AppointmentOut(BaseModel):
    id: str
    actor_id: str
    patient_id: str
    slot_id: str
    idempotency_key: str
    encounter_id: str
    state: str


class Citation(BaseModel):
    document_id: str
    page: int
    start: int
    end: int
    quote: str


class AnswerOut(BaseModel):
    action: str
    answer: str | None = None
    citations: list[Citation] = Field(default_factory=list)


class ReceptionPatient(BaseModel):
    id: str
    display_name: str


class ReceptionAppointment(BaseModel):
    id: str
    patient_id: str
    patient_name: str
    doctor_name: str
    clinic_name: str
    starts_at: datetime
    ends_at: datetime
    state: str
    booked_via: str


class ReceptionWorkspace(BaseModel):
    date: CalendarDate
    today: CalendarDate
    server_now: datetime
    patients: list[ReceptionPatient]
    appointments: list[ReceptionAppointment]
    truncated: bool


class PreparationNote(Input):
    note: str = Field(max_length=2000)
    expected_version: int = Field(ge=0)


class PreparationAttachment(Input):
    document_id: str = Field(min_length=1, max_length=100)


class PreparationDocument(BaseModel):
    id: str
    state: str
    page_count: int
    added_at: datetime


class AppointmentPreparation(BaseModel):
    appointment_id: str
    note: str
    version: int
    updated_at: datetime | None
    documents: list[PreparationDocument]


class UpcomingAppointment(BaseModel):
    id: str
    patient_id: str
    patient_name: str
    doctor_name: str
    specialty: str
    clinic_name: str
    time_zone: str
    starts_at: datetime
    ends_at: datetime
    preparation: AppointmentPreparation


class PatientOverview(BaseModel):
    server_now: datetime
    appointment: UpcomingAppointment | None
