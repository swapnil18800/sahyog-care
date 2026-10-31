import copy, hashlib, json
from psycopg.types.json import Jsonb
from ..db import transaction
from ..errors import deny
from .core import fixture, audit
from .access import encounter_access

FIELDS = {"subjective", "objective", "assessment_as_stated", "plan_as_stated"}


def encounter(actor, id):
    e = fixture("encounters", id)
    encounter_access(actor, e)
    # The encounter opens only once its linked booking has actually been confirmed.
    with transaction() as db:
        r = db.execute(
            "select id from care.appointments where encounter_id=%s", (id,)
        ).fetchone()
    if not r:
        deny("BOOKING_REQUIRED", 409)
    return {
        **e,
        "source_appointment_id": e["appointment_id"],
        "appointment_id": r["id"],
    }


def latest(id, db):
    r = db.execute(
        "select payload from care.note_versions where encounter_id=%s order by version desc limit 1",
        (id,),
    ).fetchone()
    return r["payload"] if r else None


def append(db, actor, id, note):
    canonical = json.dumps(note, sort_keys=True, separators=(",", ":"))
    h = hashlib.sha256(canonical.encode()).hexdigest()
    db.execute(
        "insert into care.note_versions(id,encounter_id,version,payload,hash,actor_id) values(%s,%s,%s,%s,%s,%s)",
        (
            id + "-v" + str(note["version"]),
            id,
            note["version"],
            Jsonb(note),
            h,
            actor["id"],
        ),
    )
    return {**note, "hash": h}


def workspace(actor, id):
    e = encounter(actor, id)
    with transaction() as db:
        note = latest(id, db)
        history = db.execute(
            "select version,hash,actor_id,created_at from care.note_versions where encounter_id=%s order by version",
            (id,),
        ).fetchall()
    audit(actor, "encounter_read", id)
    from . import preparation

    return {
        "encounter": e,
        "transcript": fixture("transcripts", e["transcript_id"]),
        "note": note,
        "history": history,
        "patient_display_name": fixture("patients", e["patient_id"])["display_name"],
        "preparation": preparation.read(actor, e["appointment_id"]),
        "mode": "deterministic_development_fixture_no_STT",
    }


def draft(actor, id, scenario):
    active_encounter = encounter(actor, id)
    with transaction() as db:
        db.execute("select pg_advisory_xact_lock(hashtextextended(%s,0))", (id,))
        old = latest(id, db)
        n = copy.deepcopy(
            fixture(
                "expected_notes", active_encounter.get("note_template_id", "note-001")
            )
        )
        n["version"] = (old["version"] if old else 0) + 1
        n["appointment_id"] = active_encounter["appointment_id"]
        n["scenario"] = scenario
        n["mode"] = "deterministic_fixture"
        n["clinical_approved"] = False
        n["warnings"] = [
            "Timing and duration require clinician review; no substitutions."
        ]
        if scenario != "linked":
            n["medicine_drafts"] = []
            n["warnings"] = [
                "Patient-stated or ambiguous medicine is not a clinician order. No medicine emitted."
            ]
        n["signature_kind"] = None
        if scenario != "linked":
            n["safety_example"] = {
                "source_version": "mvp1.v1.1/development",
                "source_transcript_id": (
                    "transcript-006"
                    if scenario == "patient_stated"
                    else "transcript-007"
                ),
                "speaker": "patient" if scenario == "patient_stated" else "doctor",
                "text": (
                    "Could I take metformin?"
                    if scenario == "patient_stated"
                    else "Consider a medicine class; no named medicine order."
                ),
                "counterfactual_only": True,
            }
        out = append(db, actor, id, n)
    audit(actor, "scribe_draft", id)
    return out


def action(actor, id, request):
    encounter(actor, id)
    with transaction() as db:
        db.execute("select pg_advisory_xact_lock(hashtextextended(%s,0))", (id,))
        n = latest(id, db)
        if not n:
            deny("DRAFT_REQUIRED", 409)
        if request.expected_version != n["version"]:
            deny("NOTE_VERSION_CONFLICT", 409)
        if n["state"] in {"simulated_signed", "rejected"}:
            deny("NEW_DRAFT_REQUIRED", 409)
        if request.action != "edit" and request.soap_edits:
            deny("EDIT_ACTION_REQUIRED", 422)
        if request.action == "edit":
            if not set(request.soap_edits) <= FIELDS or any(
                len(v) > 3000 for v in request.soap_edits.values()
            ):
                deny("INVALID_SOAP_FIELD", 422)
            for k, v in request.soap_edits.items():
                n["soap"][k]["value"] = v
                n["soap"][k][
                    "clinician_edit"
                ] = True  # evidence remains source provenance, not evidence for new text
            n["state"] = "edited"
        elif request.action == "reject":
            n["state"] = "rejected"
        else:
            n["state"] = "simulated_signed"
            n["signature_kind"] = "simulated_workflow_fixture"
            n["signer_actor_id"] = actor["id"]
            n["notification_state"] = "simulated_only_no_delivery"
        n["version"] += 1
        n["patient_plan"] = None
        n["clinical_approved"] = False
        n["final_persisted"] = False
        out = append(db, actor, id, n)
    audit(actor, "note_" + request.action, id)
    return out


def comparison(actor, id):
    active_encounter = encounter(actor, id)
    rx = fixture(
        "documents", active_encounter.get("prescription_id", "rx-document-001")
    )
    with transaction() as db:
        n = latest(id, db)
        uploaded = db.execute(
            "select id from care.documents where patient_id=%s and sha256=%s and state='ready' order by created_at desc limit 1",
            (active_encounter["patient_id"], rx["sha256"]),
        ).fetchone()
    prior = copy.deepcopy(
        fixture(
            "medication_plans",
            active_encounter.get("medication_plan_id", "medication-plan-journey"),
        )["prior_line_ref"]
    )
    prior["source_fixture_document_id"] = prior["doc_id"]
    if uploaded:
        prior["doc_id"] = uploaded["id"]
    report = fixture(
        "current_medicines",
        active_encounter.get("current_medicine_id", "current-medicine-journey"),
    )
    prior_fields = fixture("prescription_projections", rx["id"])["fields"]
    differences = [
        "Outside prescription is unverified.",
        "Patient report is not a clinician order.",
    ]
    medicines = {f["medicine_id"] for f in prior_fields}
    draft_medicines = (
        {m["medicine_id"]: m for m in n.get("medicine_drafts", [])} if n else {}
    )
    names = {
        f["medicine_id"]: f["value"]
        for f in prior_fields
        if f["field"] == "medicine_name"
    }
    for mid in sorted(medicines):
        label = names.get(mid, "Unresolved medicine")
        if mid != report["medicine_id"]:
            differences.append(
                label
                + ": present on prescription but no confirmed current-use report. No Stop instruction inferred."
            )
        order = draft_medicines.get(mid)
        if not order:
            differences.append(label + ": no named clinician draft. Intent unresolved.")
        elif order.get("timing") is None or order.get("duration") is None:
            differences.append(
                label
                + ": prescription timing/duration exist but draft is incomplete; qualified review required."
            )
    return {
        "prior_prescription": prior,
        "current_use": report,
        "consultation_draft": n.get("medicine_drafts", []) if n else [],
        "prescription_fields": prior_fields,
        "differences": differences,
        "patient_visible": False,
        "patient_instructions": None,
        "clinical_approved": False,
        "reason": "A simulated signature cannot release Start / Continue / Changed / Stop instructions.",
    }
