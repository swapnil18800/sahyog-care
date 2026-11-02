"""Versioned doctor consultation HTTP contracts, separate from fixture scribe."""

from datetime import date, datetime
from typing import Any, Literal
from pydantic import BaseModel, Field, ConfigDict, StrictBool


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SOAP(StrictModel):
    subjective: str = Field(min_length=1, max_length=12000)
    objective: str = Field(min_length=1, max_length=12000)
    assessment_as_stated: str = Field(min_length=1, max_length=12000)
    plan_as_stated: str = Field(min_length=1, max_length=12000)


class ConsultationStart(StrictModel):
    recording_consent: StrictBool


class TranscriptDraft(StrictModel):
    transcript: str = Field(min_length=1, max_length=40000)
    expected_version: int = Field(ge=1)


class SOAPSave(StrictModel):
    soap: SOAP
    expected_version: int = Field(ge=1)


class ConsultationSign(StrictModel):
    reviewed: StrictBool
    expected_version: int = Field(ge=1)


class ConsultationOut(BaseModel):
    id: str
    appointment_id: str
    patient_id: str
    doctor_id: str
    state: Literal["recording", "draft", "signed"]
    version: int
    transcript: str
    soap: SOAP | None
    mode: str
    reviewed: bool
    signed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    clinical_approved: Literal[False] = False
    signature_kind: Literal["simulated_clinician_attestation"] | None = None


class DoctorAppointment(BaseModel):
    id: str
    patient_id: str
    patient_name: str
    starts_at: datetime
    ends_at: datetime
    state: str
    doctor_name: str
    clinic_name: str
    consultation_id: str | None = None
    consultation_state: str | None = None


class DoctorWorkspace(BaseModel):
    server_now: datetime
    display_name: str
    period: str
    date: date
    appointments: list[DoctorAppointment]
    transcription_enabled: bool
    transcription_model: str
    audio_max_bytes: int
    audio_max_seconds: int


class HistoryCondition(BaseModel):
    id: str
    condition: str
    history: str


class HistoryPage(BaseModel):
    page_number: int
    text: str


class HistoryRecord(BaseModel):
    id: str
    title: str
    document_type: str
    recorded_on: date
    pages: list[HistoryPage]


class SummaryPatient(BaseModel):
    id: str
    display_name: str


class DoctorSummary(BaseModel):
    appointment: DoctorAppointment
    patient: SummaryPatient
    preparation: dict[str, Any]
    conditions: list[HistoryCondition]
    records: list[HistoryRecord]
    prescriptions: list[HistoryRecord]
    consultation: ConsultationOut | None


class PatientConsultation(BaseModel):
    id: str
    appointment_id: str
    doctor_name: str
    signed_at: datetime
    soap: SOAP
    signature_kind: Literal["simulated_clinician_attestation"]
    clinical_approved: Literal[False] = False
    medication_instructions_withheld: Literal[True] = True


class PatientConsultations(BaseModel):
    items: list[PatientConsultation]
