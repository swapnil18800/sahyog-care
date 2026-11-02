"""Thin verified-role HTTP adapters for the doctor day brief."""

from datetime import date as CalendarDate
from typing import Annotated
from fastapi import APIRouter, Depends
from .auth import actor
from .doctor_brief_schemas import (
    DoctorBrief,
    DoctorAssistantRequest,
    DoctorAssistantResponse,
)
from .services import doctor_brief

router = APIRouter(prefix="/api/v1")
Actor = Annotated[dict, Depends(actor)]


@router.get("/doctor/brief", response_model=DoctorBrief)
def brief(a: Actor, date: CalendarDate | None = None):
    return doctor_brief.brief(a, date)


@router.post("/doctor/assistant", response_model=DoctorAssistantResponse)
def assistant(a: Actor, request: DoctorAssistantRequest):
    return doctor_brief.answer(a, request.message, request.date)
