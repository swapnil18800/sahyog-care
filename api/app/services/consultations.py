"""Appointment-scoped doctor workspace and reviewed SOAP publication.

Authorization stays in these services, never in LangGraph/model/browser state.
Raw audio is validated and canonicalised in memory, then discarded after the call.
"""

import hashlib
import io
import json
import re
import uuid
import wave
from datetime import date, timedelta
from psycopg.types.json import Jsonb
from ..db import transaction
from ..errors import deny
from ..ai import gateway
from ..ai.settings import settings
from ..ai.consultation_workflow import run as draft_workflow
from .core import audit
from . import preparation

APPOINTMENT_SELECT = """select a.id,a.patient_id,a.state,s.starts_at,s.ends_at,s.doctor_id,
 d.display_name as doctor_name,c.name as clinic_name,
 coalesce(f.payload->>'display_name',p.display_name,'Patient') as patient_name,
 v.id as consultation_id,v.state as consultation_state
 from care.appointments a join care.slots s on s.id=a.slot_id
 join care.doctors d on d.id=s.doctor_id join care.clinics c on c.id=s.clinic_id
 left join care.fixtures f on f.kind='patients' and f.id=a.patient_id
 left join care.patient_profiles p on p.id=a.patient_id
 left join care.consultations v on v.appointment_id=a.id """
PRIVATE_FIELDS = {
    "processing_token",
    "processing_started_at",
    "recording_consent",
    "creator_actor_id",
    "signer_actor_id",
}
WITHHELD = "Medication and treatment instructions are withheld in this demo. Please contact your clinician."


def _doctor(actor):
    if actor["role"] != "doctor" or not actor.get("doctor_id"):
        deny("DOCTOR_REQUIRED")


def _appointment(db, actor, id):
    _doctor(actor)
    row = db.execute(APPOINTMENT_SELECT + " where a.id=%s", (id,)).fetchone()
    if not row:
        deny("NOT_FOUND", 404)
    if row["doctor_id"] != actor["doctor_id"]:
        deny("APPOINTMENT_NOT_ASSIGNED")
    if row["state"] != "booked":
        deny("APPOINTMENT_CANCELLED", 409)
    return row


def _view(row):
    return {k: v for k, v in row.items() if k not in PRIVATE_FIELDS}


def _consultation(db, actor, id, lock=False):
    _doctor(actor)
    row = db.execute(
        "select * from care.consultations where id=%s"
        + (" for update" if lock else ""),
        (id,),
    ).fetchone()
    if not row:
        deny("NOT_FOUND", 404)
    appointment = _appointment(db, actor, row["appointment_id"])
    if (
        row["doctor_id"] != actor["doctor_id"]
        or row["patient_id"] != appointment["patient_id"]
    ):
        deny("APPOINTMENT_NOT_ASSIGNED")
    return row


def _editable(row, version):
    if row["version"] != version:
        deny("CONSULTATION_VERSION_CONFLICT", 409)
    if row["state"] == "signed":
        deny("SIGNED_CONSULTATION_IMMUTABLE", 409)
    if row["processing_token"]:
        deny("CONSULTATION_BUSY", 409)


def _snapshot(db, actor, row):
    payload = json.loads(json.dumps(_view(row), default=str))
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    db.execute(
        "insert into care.consultation_versions(consultation_id,version,actor_id,payload,hash) values(%s,%s,%s,%s,%s)",
        (
            row["id"],
            row["version"],
            actor["id"],
            Jsonb(payload),
            hashlib.sha256(canonical.encode()).hexdigest(),
        ),
    )


def workspace(actor, period="today", selected_date=None):
    _doctor(actor)
    cfg = settings()
    with transaction() as db:
        now = db.execute(
            "select clock_timestamp() as now, (clock_timestamp() at time zone 'Asia/Kolkata')::date as today"
        ).fetchone()
        day = selected_date or now["today"] + timedelta(days=period == "tomorrow")
        lower = (
            "(s.starts_at at time zone 'Asia/Kolkata')::date >= %s"
            if period == "upcoming" and selected_date is None
            else "(s.starts_at at time zone 'Asia/Kolkata')::date = %s"
        )
        rows = db.execute(
            APPOINTMENT_SELECT
            + " where s.doctor_id=%s and a.state='booked' and "
            + lower
            + " order by s.starts_at,a.id limit 100",
            (actor["doctor_id"], day),
        ).fetchall()
        doctor = db.execute(
            "select display_name from care.doctors where id=%s", (actor["doctor_id"],)
        ).fetchone()
    audit(actor, "doctor_schedule", None)
    return {
        "server_now": now["now"],
        "display_name": doctor["display_name"],
        "period": period,
        "date": day,
        "appointments": rows,
        "transcription_enabled": cfg.enabled,
        "transcription_model": cfg.transcription_model,
        "audio_max_bytes": cfg.max_bytes,
        "audio_max_seconds": cfg.max_seconds,
    }


def summary(actor, appointment_id):
    with transaction() as db:
        appointment = _appointment(db, actor, appointment_id)
        cases = db.execute(
            """select cc.id,cc.condition,coalesce(f.payload->>'history','') as history from care.clinical_cases cc
          left join care.fixtures f on f.kind='clinical_cases' and f.id=cc.id where cc.patient_id=%s order by cc.id""",
            (appointment["patient_id"],),
        ).fetchall()
        records = db.execute(
            "select id,title,document_type,recorded_on,pages from care.medical_records where patient_id=%s order by recorded_on desc,id",
            (appointment["patient_id"],),
        ).fetchall()
        visit = db.execute(
            "select * from care.consultations where appointment_id=%s",
            (appointment_id,),
        ).fetchone()
    for record in records:
        record["pages"] = [
            {
                "page_number": p.get("page_number", p.get("page", 1)),
                "text": p.get("visible_text", p.get("text", "")),
            }
            for p in record["pages"]
        ]
    out = {
        "appointment": appointment,
        "patient": {
            "id": appointment["patient_id"],
            "display_name": appointment["patient_name"],
        },
        "preparation": preparation.read(actor, appointment_id),
        "conditions": cases,
        "records": records,
        "prescriptions": [
            r for r in records if "prescription" in r["document_type"].lower()
        ],
        "consultation": _view(visit) if visit else None,
    }
    audit(actor, "doctor_patient_summary", appointment_id)
    return out


def start(actor, appointment_id, consent):
    if consent is not True:
        deny("RECORDING_CONSENT_REQUIRED", 422)
    with transaction() as db:
        appointment = _appointment(db, actor, appointment_id)
        db.execute(
            "select pg_advisory_xact_lock(hashtextextended(%s,0))",
            ("consultation:" + appointment_id,),
        )
        row = db.execute(
            "select * from care.consultations where appointment_id=%s",
            (appointment_id,),
        ).fetchone()
        if not row:
            row = db.execute(
                """insert into care.consultations(id,appointment_id,patient_id,doctor_id,creator_actor_id,recording_consent)
              values(%s,%s,%s,%s,%s,true) returning *""",
                (
                    str(uuid.uuid4()),
                    appointment_id,
                    appointment["patient_id"],
                    actor["doctor_id"],
                    actor["id"],
                ),
            ).fetchone()
            _snapshot(db, actor, row)
    audit(actor, "consultation_started", row["id"])
    return _view(row)


def read(actor, id):
    with transaction() as db:
        row = _consultation(db, actor, id)
    audit(actor, "consultation_read", id)
    return _view(row)


def _claim(actor, id, version):
    token = str(uuid.uuid4())
    with transaction() as db:
        row = _consultation(db, actor, id, True)
        # A crashed process leaves a bounded lease, not a permanent busy visit.
        if row["processing_token"]:
            stale = db.execute(
                "select %s < clock_timestamp()-interval '5 minutes' as stale",
                (row["processing_started_at"],),
            ).fetchone()["stale"]
            if stale:
                db.execute(
                    "update care.consultations set processing_token=null,processing_started_at=null where id=%s",
                    (id,),
                )
                row["processing_token"] = None
        _editable(row, version)
        db.execute(
            "update care.consultations set processing_token=%s,processing_started_at=clock_timestamp() where id=%s",
            (token, id),
        )
    return token


def _release(id, token):
    with transaction() as db:
        db.execute(
            "update care.consultations set processing_token=null,processing_started_at=null where id=%s and processing_token=%s and state<>'signed'",
            (id, token),
        )


def _store_draft(actor, id, version, token, result):
    with transaction() as db:
        row = _consultation(db, actor, id, True)
        if (
            row["processing_token"] != token
            or row["version"] != version
            or row["state"] == "signed"
        ):
            deny("CONSULTATION_VERSION_CONFLICT", 409)
        row = db.execute(
            """update care.consultations set transcript=%s,soap=%s,mode=%s,state='draft',version=version+1,
           reviewed=false,processing_token=null,processing_started_at=null,updated_at=clock_timestamp() where id=%s returning *""",
            (result["transcript"], Jsonb(result["soap"]), result["mode"], id),
        ).fetchone()
        _snapshot(db, actor, row)
    audit(actor, "consultation_drafted", id)
    return _view(row)


def draft(actor, id, transcript, version):
    token = _claim(actor, id, version)
    try:
        result = draft_workflow(actor, id, transcript)
        return _store_draft(actor, id, version, token, result)
    finally:
        _release(id, token)


def validate_audio(raw, mime):
    cfg = settings()
    if not raw or len(raw) > cfg.max_bytes:
        deny("AUDIO_SIZE_LIMIT", 422)
    if mime.split(";")[0].lower() not in {"audio/wav", "audio/x-wav", "audio/wave"}:
        deny("WAV_AUDIO_REQUIRED", 422)
    try:
        if raw[:4] != b"RIFF" or raw[8:12] != b"WAVE":
            raise ValueError()
        with wave.open(io.BytesIO(raw), "rb") as source:
            if (
                source.getnchannels() != 1
                or source.getsampwidth() != 2
                or source.getframerate() != 16000
                or source.getcomptype() != "NONE"
            ):
                raise ValueError()
            frames = source.getnframes()
            duration = frames / 16000
            if duration <= 0 or duration > cfg.max_seconds:
                raise ValueError()
            pcm = source.readframes(frames)
            if len(pcm) != frames * 2:
                raise ValueError()
        target = io.BytesIO()
        with wave.open(target, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(16000)
            wav.writeframes(pcm)
        return target.getvalue(), duration
    except (wave.Error, EOFError, ValueError, OverflowError):
        deny("INVALID_OR_TOO_LONG_WAV_AUDIO", 422)


def _store_transcript(actor, id, version, token, text):
    # Preserve a paid transcription even if SOAP generation later fails. No audio retained.
    with transaction() as db:
        row = _consultation(db, actor, id, True)
        if (
            row["processing_token"] != token
            or row["version"] != version
            or row["state"] == "signed"
        ):
            deny("CONSULTATION_VERSION_CONFLICT", 409)
        row = db.execute(
            """update care.consultations set transcript=%s,soap=null,state='recording',mode='transcript_ready_for_review',
          version=version+1,updated_at=clock_timestamp() where id=%s returning *""",
            (text, id),
        ).fetchone()
        _snapshot(db, actor, row)
    return row["version"]


def audio(actor, id, raw, mime, version):
    # Authorize before parsing private source bytes or performing any provider work.
    with transaction() as db:
        _consultation(db, actor, id)
    canonical, duration = validate_audio(raw, mime)
    token = _claim(actor, id, version)
    try:
        text = gateway.transcribe(actor, id, canonical, duration)
        version = _store_transcript(actor, id, version, token, text)
        result = draft_workflow(actor, id, text)
        return _store_draft(actor, id, version, token, result)
    finally:
        _release(id, token)


def save(actor, id, version, soap):
    if any(not value.strip() for value in soap.values()):
        deny("EMPTY_SOAP_FIELD", 422)
    with transaction() as db:
        row = _consultation(db, actor, id, True)
        _editable(row, version)
        if not row["soap"]:
            deny("DRAFT_REQUIRED", 409)
        row = db.execute(
            "update care.consultations set soap=%s,version=version+1,reviewed=false,mode='clinician_edited',updated_at=clock_timestamp() where id=%s returning *",
            (Jsonb(soap), id),
        ).fetchone()
        _snapshot(db, actor, row)
    audit(actor, "consultation_edited", id)
    return _view(row)


def sign(actor, id, version, reviewed):
    if reviewed is not True:
        deny("SOAP_REVIEW_REQUIRED", 422)
    with transaction() as db:
        row = _consultation(db, actor, id, True)
        if row["state"] == "signed" and row["version"] == version + 1:
            return _view(row)  # A response-loss retry never duplicates the signature.
        _editable(row, version)
        if (
            row["state"] != "draft"
            or not row["soap"]
            or all(value.strip() == "Not discussed." for value in row["soap"].values())
        ):
            deny("DRAFT_REQUIRED", 409)
        row = db.execute(
            """update care.consultations set state='signed',version=version+1,reviewed=true,signer_actor_id=%s,
          signature_kind='simulated_clinician_attestation',signed_at=clock_timestamp(),updated_at=clock_timestamp() where id=%s returning *""",
            (actor["id"], id),
        ).fetchone()
        _snapshot(db, actor, row)
    audit(actor, "consultation_signed", id)
    return _view(row)


def patient_projection(soap, medicine_names):
    # Signing a synthetic note does not approve patient medication directions.
    unsafe = re.compile(
        r"(?:\d\s*(?:mg|mcg|ml|iu|units?)\b)|\b(?:mg|mcg|ml|iu|units?|micrograms?|milligrams?|tablets?|pills?|capsules?|doses?|dosage|medications?|medicines?|rx|prescription|consume|nightly|take\w*|use|start|stop|continue|prescrib\w*|administer\w*|inject\w*|increase|decrease|twice|daily)\b",
        re.I,
    )
    out = {}
    for field, text in soap.items():
        if (
            field == "plan_as_stated"
            or unsafe.search(text)
            or any(
                name and name.casefold() in text.casefold() for name in medicine_names
            )
        ):
            out[field] = WITHHELD
        else:
            out[field] = text
    return out


def patient_list(actor):
    if actor["role"] != "patient":
        deny("PATIENT_REQUIRED")
    with transaction() as db:
        rows = db.execute(
            """select v.id,v.appointment_id,v.soap,v.signed_at,v.signature_kind,d.display_name as doctor_name
         from care.consultations v join care.doctors d on d.id=v.doctor_id
         where v.patient_id=any(%s) and v.state='signed' order by v.signed_at desc limit 100""",
            (actor["patient_ids"],),
        ).fetchall()
        names = db.execute("select generic_name from care.pharmacy_catalog").fetchall()
    medicine_names = [
        name
        for r in names
        for name in [r["generic_name"], r["generic_name"].split()[0]]
    ]
    for row in rows:
        row["soap"] = patient_projection(row["soap"], medicine_names)
        row["clinical_approved"] = False
        row["medication_instructions_withheld"] = True
    audit(actor, "patient_signed_consultations", None)
    return {"items": rows}
