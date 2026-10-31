import uuid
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
    NoteAction,
    Draft,
    Symptom,
    AppointmentOut,
    AnswerOut,
    ReceptionWorkspace,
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
Actor = Annotated[dict, Depends(actor)]


@app.middleware("http")
async def trace(request, call_next):
    tid = str(uuid.uuid4())
    token = core.trace_id.set(tid)
    try:
        response = await call_next(request)
    except Exception:
        # Do not log exception reprs, SQL params, bearer tokens or source health text.
        response = JSONResponse(
            {"detail": {"code": "SERVICE_UNAVAILABLE"}, "trace_id": tid}, 503
        )
    response.headers["X-Trace-ID"] = tid
    response.headers["Cache-Control"] = "no-store"
    core.trace_id.reset(token)
    return response


@app.exception_handler(HTTPException)
async def http_error(request, exc):
    return JSONResponse(
        {"detail": exc.detail, "trace_id": core.trace_id.get()}, exc.status_code
    )


@app.get("/api/v1/health")
def health():
    return {
        "status": "ok",
        "version": "1",
        "synthetic": True,
        "server_now": utc_now().isoformat(),
        "data_version": "mvp1.v1.3",
        "model_calls": 0,
    }


@app.get("/api/v1/directory")
def directory(q: str = "", specialty: str = "", offset: int = 0, limit: int = 20):
    return directory_service.browse(q, specialty, offset, limit)


@app.get("/api/v1/front-desk/workspace", response_model=ReceptionWorkspace)
def reception_workspace(a: Actor, date: CalendarDate | None = None):
    return reception.workspace(a, date)


@app.get("/api/v1/me")
def me(a: Actor):
    return {"id": a["id"], "role": a["role"], "patients": patients.for_actor(a)}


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
