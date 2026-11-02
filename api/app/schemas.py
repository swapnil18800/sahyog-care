from datetime import date as CalendarDate, datetime
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict
from uuid import UUID
from .memory_schemas import MemoryOut


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Booking(Input):
    patient_id: str = Field(
        pattern=r"^patient-(?:\d{3}|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})$"
    )
    slot_id: str = Field(max_length=80)
    idempotency_key: str = Field(min_length=8, max_length=100)
    front_desk_override: bool = False


class PrescriptionTurn(Input):
    document_id: str = Field(max_length=100)
    question: str = Field(min_length=1, max_length=400)


class Question(Input):
    document_id: str = Field(max_length=100)
    question: str = Field(min_length=1, max_length=500)
    history: list[PrescriptionTurn] = Field(default_factory=list, max_length=3)
    medicine_name: (
        Literal["Metformin", "Amlodipine", "Levothyroxine", "Cetirizine"] | None
    ) = None
    memory_version: int | None = Field(default=None, ge=1)
    turn_id: UUID | None = None


class UploadIntent(Input):
    patient_id: str
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    size_bytes: int = Field(gt=0, le=20_000_000)
    mime: Literal["application/pdf", "image/png", "image/jpeg"]
    synthetic_data_confirmed: bool = False


class DocumentReview(Input):
    expected_version: int = Field(ge=1)
    decision: Literal["approve", "reject"]
    source_verified: bool = False
    synthetic_confirmed: bool = False


class DocumentRetry(Input):
    expected_version: int = Field(ge=1)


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
    version: int = 1


class BookingChange(Input):
    expected_version: int = Field(ge=1)
    idempotency_key: str = Field(min_length=8, max_length=100)


class RescheduleBooking(BookingChange):
    slot_id: str = Field(min_length=1, max_length=80)


class PatientBooking(BaseModel):
    id: str
    doctor_id: str
    doctor_name: str
    specialty: str
    clinic_name: str
    city: str
    starts_at: datetime
    ends_at: datetime
    state: str
    version: int
    can_manage: bool
    reminder_at: datetime


class PatientBookings(BaseModel):
    server_now: datetime
    items: list[PatientBooking]
    total: int
    next_offset: int | None


class Citation(BaseModel):
    document_id: str
    page: int
    start: int
    end: int
    quote: str


class MedicineReference(BaseModel):
    title: str
    url: str
    checked_on: str


class AnswerOut(BaseModel):
    action: str
    answer: str | None = None
    citations: list[Citation] = Field(default_factory=list)
    kind: Literal[
        "prescription_fact", "general_education", "clarification", "handoff"
    ] = "prescription_fact"
    references: list[MedicineReference] = Field(default_factory=list)
    medicine_names: list[str] = Field(default_factory=list)
    suggested_questions: list[str] = Field(default_factory=list)
    clinical_approved: Literal[False] = False
    memory: MemoryOut | None = None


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


class MeOut(BaseModel):
    id: str
    role: str
    username: str
    display_name: str
    role_label: str
    patients: list[ReceptionPatient]


class ConditionSupport(BaseModel):
    id: str
    condition: str
    support_title: str
    source_url: str | None
    tips: list[str]
    clinical_approved: bool


class FamiliarDoctor(BaseModel):
    id: str
    display_name: str
    specialty: str
    city: str
    past_bookings: int
    last_booked_at: datetime


class DashboardDocument(BaseModel):
    id: str
    title: str
    state: str
    page_count: int


class VisitSupport(BaseModel):
    appointment_id: str
    specialty: str
    title: str
    tips: list[str]
    source_url: str


class PatientDashboard(BaseModel):
    server_now: datetime
    display_name: str
    upcoming_count: int
    past_count: int
    cancelled_count: int
    record_count: int
    upcoming: list[PatientBooking]
    past: list[PatientBooking]
    doctors: list[FamiliarDoctor]
    conditions: list[ConditionSupport]
    documents: list[DashboardDocument]
    visit_support: list[VisitSupport] = Field(default_factory=list)


class DashboardStat(BaseModel):
    label: str
    value: int


class StaffAppointment(BaseModel):
    id: str
    patient_id: str
    patient_name: str
    doctor_name: str
    clinic_name: str
    starts_at: datetime
    ends_at: datetime
    state: str


class StaffDashboard(BaseModel):
    role: Literal["doctor", "front_desk"]
    display_name: str
    server_now: datetime
    stats: list[DashboardStat]
    appointments: list[StaffAppointment]
    can_open_consultation: bool
