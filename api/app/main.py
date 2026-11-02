import uuid
import time
from starlette.concurrency import run_in_threadpool
from . import telemetry
from datetime import date as CalendarDate
from typing import Annotated
from fastapi import FastAPI, Depends, Request, HTTPException
from fastapi.responses import JSONResponse
from .auth import actor
from .db import transaction
from .errors import deny
from .schemas import (
    Booking,
    Question,
    UploadIntent,
    DocumentReview,
    DocumentRetry,
    NoteAction,
    Draft,
    Symptom,
    AppointmentOut,
    AnswerOut,
    ReceptionWorkspace,
    BookingChange,
    RescheduleBooking,
    PatientBookings,
    MeOut,
    PatientDashboard,
    StaffDashboard,
)
from .services import (
    core,
    booking,
    records,
    scribe,
    directory as directory_service,
    handoff,
    patients,
    reception,
    dashboard,
)
from .services.access import patient_access
from .config import utc_now, STORAGE_BACKEND
from .schemas import (
    PreparationNote,
    PreparationAttachment,
    AppointmentPreparation,
    PatientOverview,
)
from .services import preparation

app = FastAPI(title="Sahyog Care API", version="1.0.0")
from .tracking_payload import TrackingPayloadMiddleware

app.add_middleware(TrackingPayloadMiddleware)
Actor = Annotated[dict, Depends(actor)]


@app.middleware("http")
async def trace(request, call_next):
    tid = str(uuid.uuid4())
    tokens = [
        (core.trace_id, core.trace_id.set(tid)),
        (telemetry.request_id, telemetry.request_id.set(tid)),
        (
            telemetry.workflow_id,
            telemetry.workflow_id.set(
                telemetry.correlation(request.headers.get("X-Workflow-ID"))
            ),
        ),
        (
            telemetry.turn_id,
            telemetry.turn_id.set(
                telemetry.correlation(request.headers.get("X-Turn-ID"))
            ),
        ),
    ]
    started = time.monotonic()
    try:
        with telemetry.safe_span(
            "api.request",
            **{
                "http.request.method": (
                    request.method
                    if request.method
                    in {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}
                    else "OTHER"
                )
            },
        ) as span:
            try:
                response = await call_next(request)
            except Exception:
                # No exception reprs, SQL params, bearer tokens or health text.
                response = JSONResponse(
                    {"detail": {"code": "SERVICE_UNAVAILABLE"}, "trace_id": tid}, 503
                )
            telemetry.set_attributes(
                span,
                **{
                    "http.route": telemetry.route_template(request),
                    "http.response.status_code": response.status_code,
                },
            )
            # Route templates contain no concrete patient/document identifiers.
            route = telemetry.route_template(request)
            method = request.method if request.method in {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"} else "OTHER"
            span.update_name(method + " " + route)
            telemetry.set_attributes(span, **{"operation.name": "api.request"})
            telemetry.http_result(span, response.status_code)
            persisted = await run_in_threadpool(
                telemetry.record_request,
                request,
                response.status_code,
                (time.monotonic() - started) * 1000,
            )
            telemetry.set_attributes(span, **{"tracking.persisted": persisted})
            ids = telemetry.current_ids()
            response.headers["X-Trace-ID"] = tid
            response.headers["X-Tracking-ID"] = tid
            response.headers["X-OTel-Trace-ID"] = ids["otel_trace_id"] or ""
            response.headers["X-Workflow-ID"] = ids["run_id"]
            response.headers["X-Turn-ID"] = ids["turn_id"]
            response.headers["X-Tracking-Persisted"] = "true" if persisted else "false"
            response.headers["Cache-Control"] = "no-store"
            return response
    finally:
        for variable, token in reversed(tokens):
            variable.reset(token)


@app.exception_handler(HTTPException)
async def http_error(request, exc):
    return JSONResponse(
        {"detail": exc.detail, "trace_id": core.trace_id.get()}, exc.status_code
    )


@app.get("/api/v1/health")
def health():
    from .ai.settings import (
        mia_settings,
        guardrail_settings,
        settings as consultation_settings,
    )

    mia_config, guard_config = mia_settings(), guardrail_settings()
    return {
        "status": "ok",
        "version": "1",
        "synthetic": True,
        "server_now": utc_now().isoformat(),
        "data_version": "mvp1.v1.3",
        "inference": {
            "consultation_enabled": consultation_settings().enabled,
            "mia_enabled": mia_config.enabled,
            "mia_model": mia_config.model,
            "mia_content_filter": (
                "combined_jev_decision" if mia_config.enabled else "local_rules"
            ),
            "record_guardrail_enabled": guard_config.enabled,
            "record_guardrail_model": guard_config.model,
        },
        "clinical_approved": False,
    }


@app.get("/api/v1/directory")
def directory(
    q: str = "", specialty: str = "", offset: int = 0, limit: int = 20, city: str = ""
):
    return directory_service.browse(q, specialty, offset, limit, city)


@app.get("/api/v1/front-desk/workspace", response_model=ReceptionWorkspace)
def reception_workspace(a: Actor, date: CalendarDate | None = None):
    return reception.workspace(a, date)


@app.get("/api/v1/me", response_model=MeOut)
def me(a: Actor):
    return dashboard.profile(a)


@app.get("/api/v1/patient/dashboard", response_model=PatientDashboard)
def patient_dashboard(a: Actor):
    return dashboard.patient(a)


@app.get("/api/v1/staff/dashboard", response_model=StaffDashboard)
def staff_dashboard(a: Actor):
    return dashboard.staff(a)


@app.get("/api/v1/patient/overview", response_model=PatientOverview)
def patient_overview(a: Actor):
    return preparation.overview(a)


@app.get("/api/v1/bookings/{id}/preparation", response_model=AppointmentPreparation)
def appointment_preparation(id: str, a: Actor):
    return preparation.read(a, id)


@app.put("/api/v1/bookings/{id}/preparation", response_model=AppointmentPreparation)
def save_preparation(id: str, r: PreparationNote, a: Actor):
    return preparation.save(a, id, r)


@app.post("/api/v1/bookings/{id}/documents", response_model=AppointmentPreparation)
def share_document(id: str, r: PreparationAttachment, a: Actor):
    return preparation.attach(a, id, r.document_id)


@app.get("/api/v1/bookings/{id}/documents/{document_id}/pages")
def appointment_document_pages(id: str, document_id: str, a: Actor):
    return preparation.pages(a, id, document_id)


@app.post("/api/v1/bookings", response_model=AppointmentOut)
def create_booking(r: Booking, a: Actor):
    return booking.book(a, r)


@app.get("/api/v1/bookings")
def bookings(a: Actor):
    with transaction() as db:
        return {
            "items": db.execute(
                "select * from care.appointments where actor_id=%s order by created_at desc",
                (a["id"],),
            ).fetchall()
        }


@app.get("/api/v1/patient/bookings", response_model=PatientBookings)
def patient_bookings(
    a: Actor, period: str = "upcoming", offset: int = 0, limit: int = 20
):
    return booking.history(a, period, offset, limit)


@app.post("/api/v1/bookings/{id}/cancel", response_model=AppointmentOut)
def cancel_booking(id: str, r: BookingChange, a: Actor):
    return booking.change(a, id, r, "cancel")


@app.post("/api/v1/bookings/{id}/reschedule", response_model=AppointmentOut)
def reschedule_booking(id: str, r: RescheduleBooking, a: Actor):
    return booking.change(a, id, r, "reschedule")


@app.get("/api/v1/patients/{pid}/documents")
def docs(pid: str, a: Actor):
    return {"items": records.documents(a, pid)}


@app.get("/api/v1/documents/{id}/pages")
def pages(id: str, a: Actor):
    return {"items": records.pages(a, id)}


@app.get("/api/v1/documents/{id}/prescription")
def prescription(id: str, a: Actor):
    return records.prescription(a, id)


@app.post("/api/v1/questions", response_model=AnswerOut)
def qa(r: Question, a: Actor):
    return records.answer(a, r)


@app.get("/api/v1/doctor/documents/review")
def document_review_queue(a: Actor):
    return records.review_queue(a)


@app.get("/api/v1/documents/{id}/review-preview")
def document_review_preview(id: str, a: Actor):
    return records.review_preview(a, id)


@app.get("/api/v1/documents/{id}/source-preview")
def document_source_preview(id: str, a: Actor):
    return records.source_preview(a, id)


@app.post("/api/v1/documents/{id}/review")
def document_source_review(id: str, r: DocumentReview, a: Actor):
    return records.review(a, id, r)


@app.post("/api/v1/documents/{id}/retry-validation")
def document_retry(id: str, r: DocumentRetry, a: Actor):
    return records.retry_validation(a, id, r)


@app.post("/api/v1/uploads")
def upload(r: UploadIntent, a: Actor):
    return records.intent(a, r)


@app.put("/api/v1/uploads/{key:path}")
async def put(key: str, request: Request, a: Actor):
    if STORAGE_BACKEND != "local":
        deny("DIRECT_STORAGE_UPLOAD_REQUIRED", 422)
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > 1_000_000:
            deny("LOCAL_UPLOAD_LIMIT", 413)
    records.local_put(a, key, bytes(data))
    return {"received": True}


@app.post("/api/v1/documents/{id}/complete")
def complete(id: str, a: Actor):
    return records.complete(a, id)


@app.get("/api/v1/encounters/{id}")
def encounter(id: str, a: Actor):
    return scribe.workspace(a, id)


@app.post("/api/v1/encounters/{id}/draft")
def draft(id: str, r: Draft, a: Actor):
    return scribe.draft(a, id, r.scenario)


@app.post("/api/v1/encounters/{id}/actions")
def action(id: str, r: NoteAction, a: Actor):
    return scribe.action(a, id, r)


@app.get("/api/v1/encounters/{id}/medication-preview")
def preview(id: str, a: Actor):
    return scribe.comparison(a, id)


@app.get("/api/v1/patients/{pid}/medication-plan")
def plan(pid: str, a: Actor):
    patient_access(a, pid, "records")
    return {
        "patient_visible": False,
        "instructions": None,
        "reason": "Clinical approval and real signature are absent.",
    }


@app.post("/api/v1/symptoms")
def symptoms(r: Symptom, a: Actor):
    return handoff.request_handoff(a, r)


@app.get("/api/v1/audit")
def audit(a: Actor, offset: int = 0, limit: int = 50):
    if a["role"] != "compliance":
        deny()
    with transaction() as db:
        r = db.execute(
            "select * from care.audit order by id desc limit %s offset %s",
            (min(100, max(1, limit)), max(0, offset)),
        ).fetchall()
    return {"items": r, "raw_text_logged": False}


# Reusable consultation services stay behind the same verified bearer-token boundary.
from .consultation_routes import router as consultation_router

app.include_router(consultation_router)


from .doctor_brief_routes import router as doctor_brief_router
from .mia_routes import router as mia_router

app.include_router(doctor_brief_router)
app.include_router(mia_router)
from .memory_routes import router as memory_router

app.include_router(memory_router)
