"""Thin HTTP adapters over reusable doctor and consultation services."""

from datetime import date as CalendarDate
from typing import Annotated, Literal
from fastapi import APIRouter, Depends, Request, Query
from starlette.concurrency import run_in_threadpool
from .auth import actor
from .consultation_schemas import (
    ConsultationStart,
    TranscriptDraft,
    SOAPSave,
    ConsultationSign,
    ConsultationOut,
    DoctorWorkspace,
    DoctorSummary,
    PatientConsultations,
)
from .services import consultations
from .ai.settings import settings
from .errors import deny

router = APIRouter(prefix="/api/v1")
Actor = Annotated[dict, Depends(actor)]


@router.get("/doctor/workspace", response_model=DoctorWorkspace)
def workspace(
    a: Actor,
    period: Literal["today", "tomorrow", "upcoming"] = "today",
    date: CalendarDate | None = None,
):
    return consultations.workspace(a, period, date)


@router.get("/doctor/appointments/{id}/summary", response_model=DoctorSummary)
def summary(id: str, a: Actor):
    return consultations.summary(a, id)


@router.post(
    "/doctor/appointments/{id}/consultations/start", response_model=ConsultationOut
)
def start(id: str, r: ConsultationStart, a: Actor):
    return consultations.start(a, id, r.recording_consent)


@router.get("/doctor/consultations/{id}", response_model=ConsultationOut)
def read(id: str, a: Actor):
    return consultations.read(a, id)


@router.post("/doctor/consultations/{id}/draft", response_model=ConsultationOut)
def draft(id: str, r: TranscriptDraft, a: Actor):
    return consultations.draft(a, id, r.transcript, r.expected_version)


@router.put("/doctor/consultations/{id}/soap", response_model=ConsultationOut)
def save(id: str, r: SOAPSave, a: Actor):
    return consultations.save(a, id, r.expected_version, r.soap.model_dump())


@router.post("/doctor/consultations/{id}/sign", response_model=ConsultationOut)
def sign(id: str, r: ConsultationSign, a: Actor):
    return consultations.sign(a, id, r.expected_version, r.reviewed)


@router.post(
    "/doctor/consultations/{id}/audio",
    response_model=ConsultationOut,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "audio/wav": {"schema": {"type": "string", "format": "binary"}}
            },
        }
    },
)
async def audio(
    id: str, a: Actor, request: Request, expected_version: int = Query(..., ge=1)
):
    # Authorize before consuming private bytes. Raw streaming avoids multipart spooling.
    await run_in_threadpool(consultations.read, a, id)
    limit = settings().max_bytes
    length = request.headers.get("content-length")
    if length:
        try:
            if int(length) > limit or int(length) < 1:
                deny("AUDIO_SIZE_LIMIT", 422)
        except ValueError:
            deny("AUDIO_SIZE_LIMIT", 422)
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > limit:
            deny("AUDIO_SIZE_LIMIT", 422)
        raw.extend(chunk)
    try:
        return await run_in_threadpool(
            consultations.audio,
            a,
            id,
            bytes(raw),
            request.headers.get("content-type", ""),
            expected_version,
        )
    finally:
        raw.clear()


@router.get("/patient/consultations", response_model=PatientConsultations)
def patient_list(a: Actor):
    return consultations.patient_list(a)
