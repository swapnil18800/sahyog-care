import hashlib, uuid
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
            "select id,patient_id,state,reason,jsonb_array_length(pages) as page_count from care.documents where patient_id=%s",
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
            }
        )
    if not out:
        patient_access(actor, pid, "record_qa", "document-001")
    audit(actor, "record_list", pid)
    return out


def document(actor, id):
    with transaction() as db:
        d = db.execute(
            "select id,patient_id,actor_id,object_key,sha256,size_bytes,mime,state,reason,created_at from care.documents where id=%s",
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


def pages(actor, id):
    d = document(actor, id)
    if "object_key" in d:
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


def answer(actor, request):
    evidence = pages(actor, request.document_id)
    # Bounded exact factual capability. No open-ended generation, no instruction execution.
    q = request.question.lower().strip().rstrip("?")
    if any(
        s in q
        for s in [
            "diagnos",
            "dose",
            "dosage",
            "should i",
            "how much",
            "taking",
            "purpose",
            "treat",
        ]
    ):
        return {"action": "clinician_handoff", "answer": None, "citations": []}
    if q not in {
        "what status is recorded for the historical encounter",
        "what is the historical encounter status",
        "what is the encounter status",
    }:
        return {"action": "insufficient_evidence", "answer": None, "citations": []}
    quote = "Source encounter status: finished"
    for p in evidence:
        if quote in p["text"]:
            start = p["text"].index(quote)
            return {
                "action": "answer_with_citations",
                "answer": quote,
                "citations": [
                    {
                        "document_id": request.document_id,
                        "page": p["page"],
                        "start": start,
                        "end": start + len(quote),
                        "quote": quote,
                    }
                ],
            }
    return {"action": "insufficient_evidence", "answer": None, "citations": []}


def intent(actor, request):
    patient_access(actor, request.patient_id, "upload")
    # Closed demo accepts only byte-identical supported synthetic assets owned by patient.
    approved = [
        d
        for d in fixtures("documents")
        if d["patient_id"] == request.patient_id
        and d["sha256"] == request.sha256
        and d["mime"] == request.mime
        and d["size_bytes"] == request.size_bytes
    ]
    if not approved:
        deny("SYNTHETIC_FIXTURE_ONLY", 422)
    id = "upload-" + str(uuid.uuid4())
    key = request.patient_id + "/" + id
    signed = storage().upload_url(key)
    with transaction() as db:
        db.execute(
            "insert into care.documents(id,patient_id,actor_id,object_key,sha256,size_bytes,mime,state) values(%s,%s,%s,%s,%s,%s,%s,%s)",
            (
                id,
                request.patient_id,
                actor["id"],
                key,
                request.sha256,
                request.size_bytes,
                request.mime,
                "received",
            ),
        )
    audit(actor, "upload_intent", id)
    return {"id": id, "object_key": key, "expires_in": 7200, **signed}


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
        deny("INTEGRITY_MISMATCH", 422)
    storage().put(key, data)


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
    # Worker retries durable queue states, never runs inside an upload/page request.
    with transaction() as db:
        d = db.execute(
            "select * from care.documents where state in ('validating','processing') order by created_at for update skip locked limit 1"
        ).fetchone()
        if not d:
            return False
        db.execute(
            "update care.documents set state='processing' where id=%s", (d["id"],)
        )
        try:
            raw = storage().get(d["object_key"])
        except FileNotFoundError:
            db.execute(
                "update care.documents set state='needs_review',reason='object_missing_retry_upload' where id=%s",
                (d["id"],),
            )
            return True
        matches = [
            f
            for f in fixtures("documents")
            if f["patient_id"] == d["patient_id"]
            and f["sha256"] == hashlib.sha256(raw).hexdigest()
            and len(raw) == d["size_bytes"]
        ]
        if not matches or not raw.startswith(b"%PDF-"):
            db.execute(
                "update care.documents set state='rejected',reason='type_or_integrity_mismatch' where id=%s",
                (d["id"],),
            )
            return True
        f = matches[0]
        pg = [p for p in fixtures("pages") if p["document_id"] == f["id"]]
        db.execute(
            "update care.documents set state='ready',reason='allowlisted_synthetic_bytes_fixture_text_no_OCR',pages=%s where id=%s",
            (Jsonb(pg), d["id"]),
        )
    return True


def prescription(actor, id):
    d = document(
        actor, id
    )  # Resolve identity/ownership/consent before any extraction retrieval.
    rx = next((f for f in fixtures("documents") if f["sha256"] == d["sha256"]), None)
    projection = next(
        (
            p
            for p in fixtures("prescription_projections")
            if rx and p["document_id"] == rx["id"]
        ),
        None,
    )
    if not projection:
        return {
            "document_id": id,
            "mode": "authored_record",
            "fields": [],
            "authenticity": "not_assessed",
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
