from ..telemetry import traced
import hashlib, uuid
from . import document_intake as intake
from .. import telemetry
from datetime import datetime, timezone, timedelta
from ..db import transaction
from psycopg.types.json import Jsonb
from ..errors import deny
from ..storage import storage
from .access import patient_access
from .core import fixture, fixtures, audit


def documents(actor, pid):
    # Scope each document separately: caregiver resource consent is not patient-wide.
    base = [d for d in fixtures("documents") if d.get("archived")]
    with transaction() as db:
        base += db.execute(
            "select id,patient_id,title,document_type,'ready' as state,page_count from care.medical_records where patient_id=%s order by recorded_on desc,id",
            (pid,),
        ).fetchall()
    with transaction() as db:
        extra = db.execute(
            "select id,patient_id,state,reason,integrity_state,scan_state,review_state,review_version,intake_kind,jsonb_array_length(pages) as page_count from care.documents where patient_id=%s",
            (pid,),
        ).fetchall()
    out = []
    for d in base + extra:
        if d["patient_id"] != pid:
            continue
        if d.get("archived") and actor["role"] != "caregiver":
            continue
        try:
            patient_access(actor, pid, "record_qa", d["id"])
        except Exception as exc:
            from fastapi import HTTPException

            if not isinstance(exc, HTTPException):
                raise
            continue
        out.append(
            {
                "id": d["id"],
                "patient_id": pid,
                "state": d.get("state", d.get("intake_status")),
                "title": d.get(
                    "title", d.get("document_type", "Uploaded record").replace("_", " ")
                ),
                "page_count": d.get("page_count", len(d.get("pages", []))),
                "reason": d.get("reason", d.get("reason_code")),
                "integrity_state": d.get("integrity_state", "verified"),
                "scan_state": d.get("scan_state", "trusted_fixture"),
                "review_state": d.get("review_state", "not_required"),
                "version": d.get("review_version", 1),
                "authenticity": (
                    "reviewed_source"
                    if d.get("review_state") == "approved"
                    else (
                        "unverified"
                        if d.get("intake_kind") == "reviewed_upload"
                        else "trusted_fixture"
                    )
                ),
            }
        )
    if not out:
        patient_access(actor, pid, "record_qa", "document-001")
    audit(actor, "record_list", pid)
    return out


@traced("source.document_access")
def document(actor, id):
    with transaction() as db:
        d = db.execute(
            "select * from care.documents where id=%s",
            (id,),
        ).fetchone()
    if not d:
        with transaction() as db:
            d = db.execute(
                "select * from care.medical_records where id=%s", (id,)
            ).fetchone()
    if not d:
        d = fixture("documents", id)
    patient_access(actor, d["patient_id"], "record_qa", id)
    audit(actor, "record_read", id)
    return d


@traced("source.authorized_pages")
def pages(actor, id):
    d = document(actor, id)
    if "object_key" in d:
        require_ready(d)
        with transaction() as db:
            data = db.execute(
                "select pages from care.documents where id=%s", (id,)
            ).fetchone()["pages"]
    elif "pages" in d:
        data = d["pages"]
    else:
        data = [p for p in fixtures("pages") if p["document_id"] == id]
    return [
        {
            "document_id": id,
            "page": p.get("page_number", p.get("page")),
            "text": p.get("visible_text", p.get("text")),
        }
        for p in data
    ]


def require_ready(d):
    if d.get("state") != "ready":
        deny("DOCUMENT_NOT_READY", 409)
    if d.get("intake_kind") == "reviewed_upload" and (
        d.get("integrity_state") != "verified"
        or d.get("scan_state") != "clean"
        or d.get("review_state") != "approved"
        or not d.get("source_verified")
    ):
        deny("DOCUMENT_REVIEW_REQUIRED", 409)
    if "object_key" in d:
        try:
            raw = storage().get(d["object_key"])
            intake.integrity(raw, d["sha256"], d["size_bytes"])
        except (FileNotFoundError, intake.IntakeError):
            with transaction() as db:
                db.execute(
                    "update care.documents set state='rejected',integrity_state='failed',pages='[]',reason='type_or_integrity_mismatch',review_version=review_version+1 where id=%s",
                    (d["id"],),
                )
            deny("DOCUMENT_INTEGRITY_FAILED", 409)


@traced("chat.prescription")
def answer(actor, request):
    # Ownership and intake gates precede any question moderation/model call.
    evidence = pages(actor, request.document_id)
    history = getattr(request, "history", [])
    if any(turn.document_id != request.document_id for turn in history):
        deny("PRESCRIPTION_CONTEXT_MISMATCH", 422)
    from .guardrails import check
    from . import prescription_chat, chat_memory
    from types import SimpleNamespace

    memory_row, duplicate = (None, None)
    medicine_name = getattr(request, "medicine_name", None)
    if getattr(request, "memory_version", None) is not None:
        memory_row, duplicate = chat_memory.prepare(
            actor,
            "prescription",
            request.document_id,
            request.memory_version,
            request.turn_id,
            request.question,
            evidence,
        )
        history = [
            SimpleNamespace(question=t["question"][:400])
            for t in memory_row["turns"][-3:]
        ]
        if memory_row["turns"]:
            medicine_name = memory_row["turns"][-1].get("medicine_name")
        if duplicate:
            result = prescription_chat.answer(
                request.document_id,
                request.question,
                evidence,
                [] if duplicate.get("medicine_name") else history,
                duplicate.get("medicine_name"),
            )
            result["memory"] = chat_memory.metadata(memory_row)
            return result

    names = prescription_chat.available_medicines(
        list(prescription_chat.source_lines(request.document_id, evidence))
    )
    decision = check(
        "Prescription conversation; recorded generic names: "
        + ", ".join(names)
        + "\n"
        + "\n".join([turn.question for turn in history] + [request.question]),
        purpose="prescription_question",
    )
    if not decision.allowed:
        action = (
            "guardrail_unavailable"
            if decision.action == "unavailable"
            else (
                "clinician_handoff"
                if decision.action == "handoff"
                else "blocked_content"
            )
        )
        return {"action": action, "answer": None, "citations": []}
    result = prescription_chat.answer(
        request.document_id,
        request.question,
        evidence,
        history,
        medicine_name,
    )
    result["memory"] = chat_memory.append(
        actor,
        "prescription",
        request.document_id,
        memory_row,
        getattr(request, "turn_id", None),
        request.question,
        result,
    )
    return result


@traced("upload.create_intent")
def intent(actor, request):
    patient_access(actor, request.patient_id, "upload")
    if request.size_bytes > intake.MAX_BYTES:
        deny("LOCAL_UPLOAD_LIMIT", 413)
    approved = [
        d
        for d in fixtures("documents")
        if d["patient_id"] == request.patient_id
        and d["sha256"] == request.sha256
        and d["mime"] == request.mime
        and d["size_bytes"] == request.size_bytes
    ]
    if not approved and any(
        d["sha256"] == request.sha256 for d in fixtures("documents")
    ):
        deny("SYNTHETIC_FIXTURE_ONLY", 422)
    if not approved and not request.synthetic_data_confirmed:
        deny("SYNTHETIC_CONFIRMATION_REQUIRED", 422)
    # Unknown files are private quarantine objects, never a promise of acceptance.
    id = "upload-" + str(uuid.uuid4())
    key = request.patient_id + "/" + id
    signed = storage().upload_url(key)
    ids = telemetry.current_ids()
    with transaction() as db:
        db.execute(
            """insert into care.documents(id,patient_id,actor_id,object_key,sha256,size_bytes,mime,state,
            intake_kind,review_state,synthetic_confirmed,upload_workflow_id,upload_request_id)
            values(%s,%s,%s,%s,%s,%s,%s,'received',%s,%s,%s,%s,%s)""",
            (
                id,
                request.patient_id,
                actor["id"],
                key,
                request.sha256,
                request.size_bytes,
                request.mime,
                "trusted_fixture" if approved else "reviewed_upload",
                "not_required" if approved else "pending",
                bool(request.synthetic_data_confirmed),
                ids.get("run_id"),
                ids.get("request_id"),
            ),
        )
    audit(actor, "upload_intent", id)
    return {"id": id, "object_key": key, "expires_in": 7200, **signed}


@traced("upload.store_file")
def local_put(actor, key, data):
    with transaction() as db:
        d = db.execute(
            "select * from care.documents where object_key=%s", (key,)
        ).fetchone()
    if not d:
        deny("NOT_FOUND", 404)
    patient_access(actor, d["patient_id"], "upload")
    if d["actor_id"] != actor["id"] or d["state"] != "received":
        deny("UPLOAD_NOT_WRITABLE", 409)
    if datetime.now(timezone.utc) - d["created_at"] > timedelta(hours=2):
        deny("UPLOAD_EXPIRED", 410)
    if len(data) != d["size_bytes"] or hashlib.sha256(data).hexdigest() != d["sha256"]:
        with transaction() as db:
            db.execute(
                "update care.documents set state='rejected',integrity_state='failed',reason='type_or_integrity_mismatch',review_version=review_version+1 where id=%s",
                (d["id"],),
            )
        deny("INTEGRITY_MISMATCH", 422)
    storage().put(key, data)


@traced("upload.complete")
def complete(actor, id):
    d = document(actor, id)
    patient_access(actor, d["patient_id"], "upload")
    if d.get("state") == "received":
        with transaction() as db:
            db.execute(
                "update care.documents set state='validating' where id=%s and state='received'",
                (id,),
            )
    return {
        "id": id,
        "state": d.get("state"),
        "processing": "Run independent worker; poll record list",
    }


def process_one():
    # No clinical content enters queue/trace metadata. The row lock prevents
    # duplicate workers processing the same upload concurrently.
    with transaction() as db:
        d = db.execute(
            "select * from care.documents where state in ('validating','processing') order by created_at for update skip locked limit 1"
        ).fetchone()
        if not d:
            return False
        db.execute(
            "update care.documents set state='processing' where id=%s", (d["id"],)
        )
        token = telemetry.workflow_id.set(d.get("upload_workflow_id"))
        try:
            try:
                raw = storage().get(d["object_key"])
                intake.integrity(raw, d["sha256"], d["size_bytes"])
            except FileNotFoundError:
                db.execute(
                    "update care.documents set state='needs_review',reason='object_missing_retry_upload',review_version=review_version+1 where id=%s",
                    (d["id"],),
                )
                return True
            except intake.IntakeError as exc:
                db.execute(
                    "update care.documents set state='rejected',integrity_state='failed',reason=%s,pages='[]',review_version=review_version+1 where id=%s",
                    (exc.code, d["id"]),
                )
                return True
            matches = [
                f
                for f in fixtures("documents")
                if f["patient_id"] == d["patient_id"]
                and f["sha256"] == d["sha256"]
                and f["mime"] == d["mime"]
                and f["size_bytes"] == len(raw)
            ]
            if d["intake_kind"] == "trusted_fixture":
                if not matches or not raw.startswith(b"%PDF-"):
                    db.execute(
                        "update care.documents set state='rejected',integrity_state='failed',reason='type_or_integrity_mismatch',pages='[]' where id=%s",
                        (d["id"],),
                    )
                    return True
                pg = [
                    p for p in fixtures("pages") if p["document_id"] == matches[0]["id"]
                ]
                db.execute(
                    "update care.documents set state='ready',reason='allowlisted_synthetic_bytes_fixture_text_no_OCR',integrity_state='verified',scan_state='trusted_fixture',pages=%s where id=%s",
                    (Jsonb(pg), d["id"]),
                )
                return True
            scan = intake.scan(raw)
            if scan != "clean":
                db.execute(
                    "update care.documents set state=%s,integrity_state='verified',scan_state=%s,reason=%s,pages='[]',review_version=review_version+1 where id=%s",
                    (
                        "rejected" if scan == "blocked" else "needs_review",
                        scan,
                        (
                            "malware_scan_blocked"
                            if scan == "blocked"
                            else "scanner_unavailable"
                        ),
                        d["id"],
                    ),
                )
                return True
            try:
                intake.structure(raw, d["mime"])
            except intake.IntakeError as exc:
                db.execute(
                    "update care.documents set state='rejected',integrity_state='failed',reason=%s,pages='[]',review_version=review_version+1 where id=%s",
                    (exc.code, d["id"]),
                )
                return True
            if d["review_state"] != "approved" or not d["source_verified"]:
                db.execute(
                    "update care.documents set state='needs_review',integrity_state='verified',scan_state='clean',reason='source_verification_required',pages='[]',review_version=review_version+1 where id=%s",
                    (d["id"],),
                )
                return True
            try:
                pg = intake.extracted_pages(raw, d["mime"])
            except intake.IntakeError as exc:
                db.execute(
                    "update care.documents set state='needs_review',integrity_state='verified',scan_state='clean',reason=%s,pages='[]',review_version=review_version+1 where id=%s",
                    (exc.code, d["id"]),
                )
                return True
            from .guardrails import check

            decision = check(
                "\n".join(p["visible_text"] for p in pg),
                purpose="prescription_extraction",
            )
            if not decision.allowed:
                unavailable = decision.action == "unavailable"
                db.execute(
                    "update care.documents set state=%s,reason=%s,pages='[]',review_version=review_version+1 where id=%s",
                    (
                        "needs_review" if unavailable else "rejected",
                        (
                            "guardrail_unavailable"
                            if unavailable
                            else "document_content_policy_blocked"
                        ),
                        d["id"],
                    ),
                )
                return True
            db.execute(
                "update care.documents set state='ready',reason='reviewed_synthetic_source_local_extraction',integrity_state='verified',scan_state='clean',pages=%s,review_version=review_version+1 where id=%s",
                (Jsonb(pg), d["id"]),
            )
            return True
        finally:
            telemetry.workflow_id.reset(token)


def prescription(actor, id):
    d = document(
        actor, id
    )  # Resolve identity/ownership/consent before any extraction retrieval.
    if "object_key" in d:
        require_ready(d)
    rx = next(
        (f for f in fixtures("documents") if f["sha256"] == d.get("sha256")), None
    )
    projection = next(
        (
            p
            for p in fixtures("prescription_projections")
            if rx and p["document_id"] == rx["id"]
        ),
        None,
    )
    if not projection:
        evidence = pages(actor, id)
        fields = []
        for page in evidence:
            for index, line in enumerate(page["text"].splitlines()):
                line = line.strip()
                if line and len(line) <= 500:
                    fields.append(
                        {
                            "field": "source_line",
                            "value": line,
                            "line_id": f"page-{page['page']}-line-{index+1}",
                            "evidence": {"page": page["page"]},
                            "uncertainty": d.get("intake_kind") == "reviewed_upload"
                            or d.get("mime") in {"image/png", "image/jpeg"},
                        }
                    )
                if len(fields) >= 30:
                    break
            if len(fields) >= 30:
                break
        return {
            "document_id": id,
            "mode": (
                "local_ocr_source_text"
                if d.get("mime") in {"image/png", "image/jpeg"}
                else "source_text_extraction"
            ),
            "fields": fields,
            "authenticity": (
                "reviewed_source_not_forensic_proof"
                if d.get("review_state") == "approved"
                else "authored_record"
            ),
            "medicine_purpose": None,
            "patient_instructions": None,
        }
    if "object_key" in d and d["state"] != "ready":
        deny("DOCUMENT_NOT_READY", 409)
    audit(actor, "prescription_read", id)
    return {
        "document_id": id,
        "mode": projection["mode"],
        "fields": projection["fields"],
        "authenticity": "not_assessed",
        "medicine_purpose": None,
        "patient_instructions": None,
    }


def retry_validation(actor, id, request):
    d = document(actor, id)
    patient_access(actor, d["patient_id"], "upload")
    if d.get("actor_id") != actor["id"]:
        deny("ACCESS_DENIED")
    with transaction() as db:
        changed = db.execute(
            """update care.documents set state='validating',reason=null,review_version=review_version+1
            where id=%s and review_version=%s and state='needs_review' and integrity_state<>'failed'
            and scan_state<>'blocked' and review_state<>'rejected' returning id,review_version""",
            (id, request.expected_version),
        ).fetchone()
        if not changed:
            deny("DOCUMENT_REVIEW_CONFLICT", 409)
    audit(actor, "document_validation_retry", id)
    return {"id": id, "state": "validating", "version": changed["review_version"]}


def _review_document(db, actor, id, lock=False):
    if actor["role"] != "doctor" or not actor.get("doctor_id"):
        deny("ACCESS_DENIED")
    row = db.execute(
        """select d.* from care.documents d where d.id=%s and d.intake_kind='reviewed_upload'
        and exists(select 1 from care.appointment_documents ad join care.appointments a on a.id=ad.appointment_id
          join care.slots s on s.id=a.slot_id where ad.document_id=d.id and a.patient_id=d.patient_id
          and a.state='booked' and s.doctor_id=%s)"""
        + (" for update" if lock else ""),
        (id, actor["doctor_id"]),
    ).fetchone()
    if not row:
        deny("ACCESS_DENIED")
    return row


def _can_review(d):
    return (
        d["state"] == "needs_review"
        and d["integrity_state"] == "verified"
        and d["scan_state"] == "clean"
        and d["review_state"] == "pending"
    )


def review_queue(actor):
    if actor["role"] != "doctor" or not actor.get("doctor_id"):
        deny("ACCESS_DENIED")
    with transaction() as db:
        rows = db.execute(
            """select d.*,coalesce(f.payload->>'display_name',p.display_name,'Patient') as patient_name
            from care.documents d left join care.fixtures f on f.kind='patients' and f.id=d.patient_id
            left join care.patient_profiles p on p.id=d.patient_id
            where d.intake_kind='reviewed_upload' and d.state='needs_review'
            and exists(select 1 from care.appointment_documents ad join care.appointments a on a.id=ad.appointment_id
             join care.slots s on s.id=a.slot_id where ad.document_id=d.id and a.patient_id=d.patient_id
             and a.state='booked' and s.doctor_id=%s) order by d.created_at limit 50""",
            (actor["doctor_id"],),
        ).fetchall()
    audit(actor, "document_review_list", None)
    return {
        "items": [
            {
                **{
                    key: d[key]
                    for key in (
                        "id",
                        "patient_id",
                        "patient_name",
                        "mime",
                        "size_bytes",
                        "created_at",
                        "state",
                        "reason",
                        "scan_state",
                        "review_state",
                    )
                },
                "version": d["review_version"],
                "can_approve": _can_review(d),
            }
            for d in rows
        ]
    }


def review_preview(actor, id):
    with transaction() as db:
        d = _review_document(db, actor, id)
    if not _can_review(d):
        deny("DOCUMENT_REVIEW_NOT_ALLOWED", 409)
    try:
        raw = storage().get(d["object_key"])
        intake.integrity(raw, d["sha256"], d["size_bytes"])
        intake.structure(raw, d["mime"])
        preview = intake.extracted_pages(raw, d["mime"])
        images = intake.preview_images(raw, d["mime"])
    except (FileNotFoundError, intake.IntakeError):
        deny("DOCUMENT_PREVIEW_UNAVAILABLE", 409)
    audit(actor, "document_review_preview", id)
    return {
        "id": id,
        "version": d["review_version"],
        "items": [
            {"document_id": id, "page": p["page_number"], "text": p["visible_text"]}
            for p in preview
        ],
        "authenticity": "not_automatically_proven",
        "images": images,
    }


@traced("source.file_preview")
def source_preview(actor, id):
    """Owner-only sanitised file view, independent of clinical source approval."""
    d = document(actor, id)
    patient_access(actor, d["patient_id"], "upload", id)
    if (
        "object_key" not in d
        or d.get("state") not in {"ready", "needs_review"}
        or d.get("integrity_state") != "verified"
        or d.get("scan_state") not in {"clean", "trusted_fixture"}
        or d.get("review_state") == "rejected"
    ):
        deny("DOCUMENT_PREVIEW_UNAVAILABLE", 409)
    try:
        raw = storage().get(d["object_key"])
        intake.integrity(raw, d["sha256"], d["size_bytes"])
        intake.structure(raw, d["mime"])
        images = intake.preview_images(raw, d["mime"])
    except (FileNotFoundError, intake.IntakeError):
        deny("DOCUMENT_PREVIEW_UNAVAILABLE", 409)
    audit(actor, "document_source_preview", id)
    return {"id": id, "images": images, "authenticity": "not_automatically_proven"}


@traced("upload.review")
def review(actor, id, request):
    with transaction() as db:
        d = _review_document(db, actor, id, lock=True)
        if d["review_version"] != request.expected_version:
            deny("DOCUMENT_REVIEW_CONFLICT", 409)
        if not _can_review(d):
            deny("DOCUMENT_REVIEW_NOT_ALLOWED", 409)
        if request.decision == "approve":
            if not request.source_verified or not request.synthetic_confirmed:
                deny("DOCUMENT_SOURCE_CONFIRMATION_REQUIRED", 422)
            # Approval cannot override integrity, scanning or structural failures.
            try:
                raw = storage().get(d["object_key"])
                intake.integrity(raw, d["sha256"], d["size_bytes"])
                intake.structure(raw, d["mime"])
            except (FileNotFoundError, intake.IntakeError):
                deny("DOCUMENT_REVIEW_NOT_ALLOWED", 409)
        approved = request.decision == "approve"
        db.execute(
            """update care.documents set state=%s,review_state=%s,source_verified=%s,
            synthetic_confirmed=%s,reviewed_by_actor_id=%s,reviewed_at=clock_timestamp(),
            review_version=review_version+1,reason=%s,pages='[]' where id=%s""",
            (
                "validating" if approved else "rejected",
                "approved" if approved else "rejected",
                bool(request.source_verified and approved),
                bool(request.synthetic_confirmed and approved),
                actor["id"],
                (
                    "review_approved_awaiting_extraction"
                    if approved
                    else "source_review_rejected"
                ),
                id,
            ),
        )
    audit(actor, "document_source_review", id, "allow" if approved else "deny")
    return {
        "id": id,
        "state": "validating" if approved else "rejected",
        "version": d["review_version"] + 1,
    }
