"""Typed, read-only doctor brief and scoped assistant contracts."""

from datetime import date as CalendarDate, datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
from .consultation_schemas import DoctorAppointment
from .memory_schemas import MemoryOut
from uuid import UUID


class DoctorIdentity(BaseModel):
    id: str
    display_name: str
    specialty: str


class ReadingArticle(BaseModel):
    id: str
    title: str
    url: str
    publisher: str
    summary: str


class PatientMix(BaseModel):
    condition: str
    patient_count: int


class BusyHour(BaseModel):
    hour: int
    label: str
    appointment_count: int


class SurgeryStatus(BaseModel):
    status: Literal["not_tracked"] = "not_tracked"
    count: None = None
    message: str = (
        "Surgery planning is not tracked in this app. Confirm with your clinical team."
    )


class DoctorBrief(BaseModel):
    server_now: datetime
    date: CalendarDate
    doctor: DoctorIdentity
    appointment_count: int
    unique_patient_count: int
    patient_mix: list[PatientMix]
    busiest_hours: list[BusyHour]
    surgeries: SurgeryStatus
    articles: list[ReadingArticle]
    prompts: list[str]


class DoctorAssistantRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(min_length=1, max_length=2000)
    date: CalendarDate | None = None
    previous_intent: (
        Literal["brief", "appointments", "patients", "busiest", "articles", "surgery"]
        | None
    ) = None
    previous_date: CalendarDate | None = None
    memory_version: int | None = Field(default=None, ge=1)
    turn_id: UUID | None = None


class DoctorAssistantResponse(BaseModel):
    message: str
    intent: str
    brief: DoctorBrief | None = None
    appointments: list[DoctorAppointment] = Field(default_factory=list)
    articles: list[ReadingArticle] = Field(default_factory=list)
    bounded: Literal[True] = True
    model_called: Literal[False] = False
    memory: MemoryOut | None = None
