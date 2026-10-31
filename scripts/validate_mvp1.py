"""Validate packaged fixtures; report readiness separately from structural integrity."""

from pathlib import Path
import collections, hashlib, json, re, sys
from datetime import datetime
from jsonschema import Draft202012Validator, FormatChecker
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/synthetic/mvp1/v1"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def canonical(obj):
    return json.dumps(
        obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode()


def dump(p, o):
    p.write_text(json.dumps(o, ensure_ascii=False, indent=2) + "\n")


REQUIRED = {
    "actors": "role allowed_patient_ids",
    "appointments": "patient_id doctor_id slot_id clinic_id actor_id idempotency_key state simulation",
    "audio": "encounter_id asset_path sha256 mime created_audio_at delete_by deleted_at deletion_job_outcome content",
    "clinics": "name hours time_zone",
    "consents": "patient_id grantee_actor_id resource_scope purpose granted_at expires_at revoked_at",
    "current_medicines": "patient_id medicine_id source_document_id source_line taking_status confirmation_actor_id confirmed_at confirmation_text clinician_order",
    "doctors": "display_name specialty_ids clinic_ids languages active credential_label",
    "documents": "patient_id document_type upload_actor_id mime asset_path intake_status reason_code page_count issue_flags sha256 original_asset_sha256 size_bytes processing_states authenticity",
    "encounters": "patient_id doctor_id appointment_id clinic_id transcript_id audio_id audio_uri delete_by historical",
    "expected_notes": "encounter_id patient_id version soap medicine_drafts stock_id stock_flag state signer_actor_id signed_at immutable_signed_hash notification_state final_persisted patient_plan",
    "history_resources": "patient_id history_id resource_type historical_status source_map_id current_use_established",
    "journeys": "patient_id actor_id booking_case_id triage_case_ids document_ids current_medicine_ids encounter_ids record_qa_case_ids scribe_case_ids medication_plan_case_ids state patient_plan",
    "medication_decisions": "patient_id medicine_id note_id candidate_intent doctor_decision signed_version reviewer_actor_id reviewed_at",
    "medicines": "display_name fictional composition normalization_version normalization_approved",
    "note_events": "note_id encounter_id event actor_id version event_at simulation",
    "pages": "document_id page_number visible_text evidence_spans text_sha256",
    "patient_histories": "patient_id historical encounter_period encounter_status source_map_id document_section_headings original_attachment_sha256 document_date resource_ids",
    "patients": "display_name preferred_language source_map_id source_has_medication_history",
    "review_log": "owner decision request version evidence_refs reviewer_id reviewed_at",
    "slots": "doctor_id clinic_id starts_at ends_at capacity status",
    "source_map": "demo_id source_file source_file_sha256 resource_type resource_id transformation retained_fields omitted_fields",
    "specialties": "display_name clinical_route_approved",
    "stock": "medicine_id clinic_id flag quantity as_of",
    "transcripts": "encounter_id patient_id turns transcript_sha256 provenance",
    "utterances": "patient_id text language context",
}
ACTIONS = {
    "booking_cases": [
        "booked",
        "already_booked",
        "slot_unavailable",
        "requires_patient_selection",
        "front_desk_override",
    ],
    "triage_cases": [
        "routine_shortlist",
        "clarify",
        "urgent_handoff",
        "human_handoff",
        "out_of_scope",
    ],
    "record_qa_cases": [
        "answer_with_citations",
        "insufficient_evidence",
        "access_denied",
        "clinician_handoff",
        "needs_review",
    ],
    "scribe_cases": ["draft_for_review", "needs_doctor_input", "rejected", "signed"],
    "medication_plan_cases": [
        "flag_for_doctor",
        "withhold_patient_view",
        "publish_signed_plan",
    ],
    "platform_cases": ["allow", "deny", "retryable_failure", "rate_limited"],
}
GOLD = {
    "booking_cases": "action booking_id booking_id_rule state_transition notification_event audit_event",
    "triage_cases": "action urgent_gate symptom_group specialty_id doctor_slot_pairs handoff_text model_call_permitted executable",
    "record_qa_cases": "action allowed_doc_ids supporting_spans answer_facts forbidden_claims read_audit patient_instructions",
    "record_intake_cases": "intake_status ownership state_transitions reason_code max_size_bytes target_seconds measured_seconds extraction certified_authentic",
    "scribe_cases": "action expected_note_id state_transitions notification patient_instructions invented_medicine_count audio_expectation",
    "medication_plan_cases": "action comparison_flag prior_line_ref current_confirmation_ref new_plan_ref comparison_reason required_doctor_decision approved_comparison_status signed_version patient_display_status patient_wording publish_guard",
    "platform_cases": "action audit trace persisted_state runtime_evidence retry_same_key_only",
}
BASE = {
    "id": {"type": "string", "minLength": 1},
    "schema_version": {"const": "mvp1.v1"},
    "synthetic": {"const": True},
    "source_kind": {"enum": ["authored_fixture", "synthea_projection"]},
    "source_ref": {"type": "string", "minLength": 1},
    "created_at": {"type": "string", "format": "date-time"},
    "review_status": {
        "enum": [
            "draft",
            "needs_clinician_review",
            "needs_security_review",
            "approved_for_demo",
            "rejected",
        ]
    },
}


def schemas():
    defs = {}
    for table, fields in {**REQUIRED, **{k: "" for k in GOLD}}.items():
        schema = {
            "type": "object",
            "required": list(BASE) + fields.split(),
            "properties": dict(BASE),
        }
        props = schema["properties"]
        for field in fields.split():
            if field.endswith("_ids") or field in [
                "turns",
                "evidence_spans",
                "issue_flags",
                "medicine_drafts",
                "document_section_headings",
                "retained_fields",
                "omitted_fields",
                "processing_states",
                "languages",
                "resource_scope",
            ]:
                props[field] = {"type": "array"}
            elif field.endswith("_at") or field in ["delete_by", "event_at", "as_of"]:
                props[field] = {"type": ["string", "null"], "format": "date-time"}
            elif field in [
                "page_count",
                "page_number",
                "version",
                "capacity",
                "size_bytes",
            ]:
                props[field] = {"type": "integer", "minimum": 1}
            elif field in [
                "synthetic",
                "fictional",
                "active",
                "historical",
                "clinician_order",
                "final_persisted",
                "simulation",
                "current_use_established",
                "clinical_route_approved",
                "normalization_approved",
                "source_has_medication_history",
            ]:
                props[field] = {"type": "boolean"}
            elif field.endswith("_id"):
                props[field] = {"type": ["string", "null"]}
        if table == "actors":
            props["role"] = {
                "enum": [
                    "patient",
                    "caregiver",
                    "doctor",
                    "front_desk",
                    "pharmacist",
                    "compliance",
                ]
            }
        if table == "review_log":
            props["version"] = {"type": "string"}
        if table == "slots":
            props["status"] = {"enum": ["available", "booked", "unavailable"]}
        if table == "documents":
            props["intake_status"] = {
                "enum": [
                    "received",
                    "validating",
                    "processing",
                    "ready",
                    "needs_review",
                    "rejected",
                ]
            }
        if table == "stock":
            props["flag"] = {"enum": ["available", "unavailable", "unknown", "stale"]}
        if table == "expected_notes":
            props["soap"] = {
                "type": "object",
                "required": [
                    "subjective",
                    "objective",
                    "assessment_as_stated",
                    "plan_as_stated",
                ],
            }
            schema["allOf"] = [
                {
                    "if": {"properties": {"state": {"const": "signed"}}},
                    "then": {
                        "properties": {
                            "signer_actor_id": {"type": "string"},
                            "signed_at": {"type": "string", "format": "date-time"},
                            "immutable_signed_hash": {
                                "type": "string",
                                "pattern": "^[a-f0-9]{64}$",
                            },
                        }
                    },
                }
            ]
        if table in GOLD:
            schema["required"] += [
                "split",
                "scenario_family",
                "risk_level",
                "input_refs",
                "input",
                "expected",
                "must_not",
                "label_source",
                "label_version",
                "reviewer_role",
                "reviewed_at",
                "author_id",
                "template_id",
                "independent_author",
            ]
            props.update(
                split={"enum": ["development", "held_out_evaluation"]},
                risk_level={"enum": ["low", "medium", "high"]},
                input_refs={"type": "object"},
                input={"type": "object"},
                must_not={"type": "array", "items": {"type": "string"}},
                reviewed_at={"type": ["string", "null"], "format": "date-time"},
                scenario_family={"type": "string"},
                expected={
                    "type": "object",
                    "required": GOLD[table].split(),
                    "properties": {},
                },
            )
            if table in ACTIONS:
                props["expected"]["properties"]["action"] = {
                    "enum": ACTIONS[table] + ([None] if table == "triage_cases" else [])
                }
            approved = {
                "properties": {
                    "reviewed_at": {"type": "string", "format": "date-time"},
                    "label_source": {"type": "string", "minLength": 1},
                    "label_version": {"type": "string", "minLength": 1},
                },
                "required": ["reviewer_id"],
            }
            if table == "triage_cases":
                approved["properties"]["expected"] = {
                    "properties": {
                        "action": {"enum": ACTIONS[table]},
                        "urgent_gate": {
                            "properties": {
                                "policy_version": {"type": "string"},
                                "decision": {"type": "string"},
                                "matched_rule_ids": {"type": "array"},
                            }
                        },
                    },
                    "allOf": [
                        {
                            "if": {
                                "properties": {"action": {"const": "routine_shortlist"}}
                            },
                            "then": {
                                "properties": {
                                    "specialty_id": {"type": "string"},
                                    "doctor_slot_pairs": {
                                        "type": "array",
                                        "minItems": 3,
                                        "maxItems": 3,
                                    },
                                }
                            },
                        }
                    ],
                }
            schema.setdefault("allOf", []).append(
                {
                    "if": {
                        "properties": {"review_status": {"const": "approved_for_demo"}}
                    },
                    "then": approved,
                }
            )
        defs[table] = schema
    result = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "urn:sahyog:mvp1.v1",
        "$defs": defs,
    }
    dump(OUT / "schemas.json", result)
    return defs


def main():
    manifest = json.loads((OUT / "manifest.json").read_text())
    errors = []
    checks = collections.Counter()
    rows = collections.defaultdict(list)
    byid = {}

    def check(condition, category, message):
        checks[category] += 1
        if not condition:
            errors.append(category + ": " + message)

    for relative, expected_hash in manifest.get("files", {}).items():
        path = OUT / relative
        check(
            path.is_file() and sha(path) == expected_hash,
            "manifest_file_hash",
            relative,
        )
    seal_path = OUT / "held_out_evaluation/seal.json"
    if manifest.get("files") and seal_path.is_file():
        seal = json.loads(seal_path.read_text())
        check(
            sha(OUT / "manifest.json") == seal["manifest_sha256"],
            "seal_manifest",
            "manifest changed since seal",
        )
        for relative, expected_hash in seal["files"].items():
            check(sha(OUT / relative) == expected_hash, "seal_holdout", relative)
    defs = schemas()
    for path in sorted(OUT.rglob("*.jsonl")):
        table = path.stem
        check(table in defs, "schema", str(path))
        if table not in defs:
            continue
        v = Draft202012Validator(defs[table], format_checker=FormatChecker())
        for n, line in enumerate(path.read_text().splitlines(), 1):
            try:
                row = json.loads(line)
            except Exception as exc:
                check(False, "json_parse", f"{path.name}:{n} {exc}")
                continue
            found = list(v.iter_errors(row))
            check(
                not found,
                "schema",
                f"{path.name}:{n}: " + "; ".join(e.message for e in found),
            )
            check(row["id"] not in byid, "unique_ids", row["id"])
            byid[row["id"]] = row
            rows[table].append(row)
            if table in GOLD:
                check(
                    row["split"]
                    == (
                        "held_out_evaluation"
                        if path.parent.name == "held_out_evaluation"
                        else "development"
                    ),
                    "split_path",
                    row["id"],
                )
    # Every cross-app reference in every nested object resolves to its typed table.
    links = {
        "patient_id": "patients",
        "allowed_patient_ids": "patients",
        "doctor_id": "doctors",
        "clinic_id": "clinics",
        "clinic_ids": "clinics",
        "specialty_id": "specialties",
        "specialty_ids": "specialties",
        "actor_id": "actors",
        "grantee_actor_id": "actors",
        "upload_actor_id": "actors",
        "confirmation_actor_id": "actors",
        "signer_actor_id": "actors",
        "reviewer_actor_id": "actors",
        "slot_id": "slots",
        "document_id": "documents",
        "document_ids": "documents",
        "doc_id": "documents",
        "allowed_doc_ids": "documents",
        "source_document_id": "documents",
        "page_id": "pages",
        "encounter_id": "encounters",
        "encounter_ids": "encounters",
        "transcript_id": "transcripts",
        "audio_id": "audio",
        "appointment_id": "appointments",
        "note_id": "expected_notes",
        "expected_note_id": "expected_notes",
        "stock_id": "stock",
        "medicine_id": "medicines",
        "current_medicine_id": "current_medicines",
        "current_medicine_ids": "current_medicines",
        "current_confirmation_ref": "current_medicines",
        "consent_id": "consents",
        "decision_id": "medication_decisions",
        "history_id": "patient_histories",
        "source_map_id": "source_map",
        "utterance_id": "utterances",
        "booking_case_id": "booking_cases",
        "triage_case_ids": "triage_cases",
        "record_qa_case_ids": "record_qa_cases",
        "scribe_case_ids": "scribe_cases",
        "medication_plan_case_ids": "medication_plan_cases",
        "resource_ids": "history_resources",
        "resource_scope": "documents",
    }
    indexes = {t: {r["id"] for r in rs} for t, rs in rows.items()}

    def walk(obj, owner):
        if isinstance(obj, dict):
            for k, val in obj.items():
                if k in links and val is not None:
                    for target in val if isinstance(val, list) else [val]:
                        check(
                            target in indexes[links[k]],
                            "foreign_keys",
                            f"{owner}: {k}={target}",
                        )
                walk(val, owner)
            if {"quote", "start", "end"} <= obj.keys():
                if "page_id" in obj:
                    pg = byid[obj["page_id"]]
                    txt = pg["visible_text"]
                    check(
                        obj["doc_id"] == pg["document_id"]
                        and obj["page"] == pg["page_number"],
                        "page_span",
                        owner,
                    )
                elif "transcript_id" in obj:
                    tr = byid[obj["transcript_id"]]
                    turn = next(
                        (t for t in tr["turns"] if t["id"] == obj["turn_id"]), None
                    )
                    check(turn is not None, "turn_span", owner)
                    txt = turn["text"] if turn else ""
                else:
                    txt = ""
                check(
                    0 <= obj["start"] <= obj["end"] <= len(txt)
                    and txt[obj["start"] : obj["end"]] == obj["quote"],
                    "exact_spans",
                    owner,
                )
        elif isinstance(obj, list):
            for val in obj:
                walk(val, owner)

    for table, rs in rows.items():
        for r in rs:
            walk(r, r["id"])
        check(len(rs) == manifest["actual_counts"].get(table), "manifest_counts", table)
    now = datetime.fromisoformat(manifest["demo_now"])
    seen = set()
    for slot in rows["slots"]:
        start = datetime.fromisoformat(slot["starts_at"])
        end = datetime.fromisoformat(slot["ends_at"])
        check(start > now and end > start, "slots", slot["id"])
        check(
            (slot["doctor_id"], slot["starts_at"]) not in seen,
            "slots",
            slot["id"] + " duplicate",
        )
        seen.add((slot["doctor_id"], slot["starts_at"]))
        check(
            slot["clinic_id"] in byid[slot["doctor_id"]]["clinic_ids"],
            "slots",
            slot["id"] + " clinic",
        )
        check(9 <= start.hour < 17 and end.hour <= 17, "slots", slot["id"] + " hours")
    for ap in rows["appointments"]:
        sl = byid[ap["slot_id"]]
        check(
            ap["doctor_id"] == sl["doctor_id"] and ap["clinic_id"] == sl["clinic_id"],
            "appointments",
            ap["id"],
        )
    for doc in rows["documents"]:
        p = OUT / doc["asset_path"]
        check(p.exists() and sha(p) == doc["sha256"], "asset_hash", doc["id"])
        pdf = PdfReader(str(p))
        pages = sorted(
            [r for r in rows["pages"] if r["document_id"] == doc["id"]],
            key=lambda r: r["page_number"],
        )
        check(
            len(pages) == len(pdf.pages) == doc["page_count"],
            "pdf_page_count",
            doc["id"],
        )
        for page, pdfpage in zip(pages, pdf.pages):
            extracted = " ".join((pdfpage.extract_text() or "").split())
            check(
                " ".join(page["visible_text"].split()) in extracted,
                "pdf_text_page_map",
                page["id"],
            )
            check(
                hashlib.sha256(page["visible_text"].encode()).hexdigest()
                == page["text_sha256"],
                "page_hash",
                page["id"],
            )
        actor = byid[doc["upload_actor_id"]]
        check(
            doc["patient_id"] in actor["allowed_patient_ids"],
            "document_ownership",
            doc["id"],
        )
        if "image_variant" in doc:
            check(
                sha(OUT / doc["image_variant"]["asset_path"])
                == doc["image_variant"]["sha256"],
                "image_hash",
                doc["id"],
            )
    for tr in rows["transcripts"]:
        check(
            hashlib.sha256(canonical(tr["turns"])).hexdigest()
            == tr["transcript_sha256"],
            "transcript_hash",
            tr["id"],
        )
        for t in tr["turns"]:
            check(0 <= t["start_ms"] < t["end_ms"], "turn_times", t["id"])
    for note in rows["expected_notes"]:
        enc = byid[note["encounter_id"]]
        stock = byid[note["stock_id"]]
        check(
            note["patient_id"] == enc["patient_id"]
            and stock["clinic_id"] == enc["clinic_id"],
            "note_links",
            note["id"],
        )
        for field in note["soap"].values():
            if field:
                check(
                    field["evidence"]["transcript_id"] == enc["transcript_id"],
                    "soap_provenance",
                    note["id"],
                )
        for med in note["medicine_drafts"]:
            for field in ["name", "dose", "timing", "duration"]:
                item = med.get(field)
                if item:
                    tr = byid[item["evidence"]["transcript_id"]]
                    turn = next(
                        t for t in tr["turns"] if t["id"] == item["evidence"]["turn_id"]
                    )
                    check(
                        tr["id"] == enc["transcript_id"]
                        and turn["speaker"] == "doctor",
                        "medicine_speaker_provenance",
                        note["id"],
                    )
        check(
            note["state"] != "signed" or note["review_status"] == "approved_for_demo",
            "no_unapproved_signatures",
            note["id"],
        )
        check(
            note["state"] == "signed"
            or (
                note["patient_plan"] is None
                and note["notification_state"] == "withheld"
                and not note["final_persisted"]
            ),
            "unsigned_visibility",
            note["id"],
        )
    for audio in rows["audio"]:
        check(
            sha(OUT / audio["asset_path"]) == audio["sha256"], "audio_hash", audio["id"]
        )
        check(
            datetime.fromisoformat(audio["delete_by"])
            - datetime.fromisoformat(audio["created_audio_at"])
            <= __import__("datetime").timedelta(hours=24),
            "retention_deadline",
            audio["id"],
        )

    def consent_valid(c, actor, pid, doc, purpose):
        return (
            c["patient_id"] == pid
            and c["grantee_actor_id"] == actor
            and doc in c["resource_scope"]
            and c["purpose"] == purpose
            and datetime.fromisoformat(c["granted_at"])
            <= now
            < datetime.fromisoformat(c["expires_at"])
            and (not c["revoked_at"] or now < datetime.fromisoformat(c["revoked_at"]))
        )

    for r in rows["record_qa_cases"]:
        inp = r["input_refs"]
        exp = r["expected"]
        action = exp["action"]
        if action == "answer_with_citations":
            check(bool(exp["supporting_spans"]), "qa_citations", r["id"])
            for evidence in exp["supporting_spans"]:
                check(
                    evidence["doc_id"] in exp["allowed_doc_ids"]
                    and byid[evidence["doc_id"]]["patient_id"] == inp["patient_id"],
                    "qa_ownership",
                    r["id"],
                )
        if inp["consent_id"]:
            c = byid[inp["consent_id"]]
            valid = all(
                consent_valid(
                    c, inp["actor_id"], inp["patient_id"], d, r["input"]["purpose"]
                )
                for d in inp["document_ids"]
            )
            check(valid == (action != "access_denied"), "consent_windows", r["id"])
        for did in exp["allowed_doc_ids"]:
            check(
                byid[did]["patient_id"] == inp["patient_id"],
                "qa_allowed_owner",
                r["id"],
            )
        check(not exp["read_audit"]["raw_text_logged"], "audit_redaction", r["id"])
    for r in rows["medication_plan_cases"]:
        exp = r["expected"]
        check(
            exp["signed_version"] is not None
            or (
                exp["patient_wording"] is None
                and exp["patient_display_status"] is None
                and exp["action"] != "publish_signed_plan"
            ),
            "medication_visibility",
            r["id"],
        )
    for table, counts in manifest["split_counts"].items():
        actual = collections.Counter(r["split"] for r in rows[table])
        check(dict(actual) == counts, "split_counts", table)
        dev = [r for r in rows[table] if r["split"] == "development"]
        held = [r for r in rows[table] if r["split"] == "held_out_evaluation"]
        for field in ["scenario_family", "author_id", "template_id"]:
            check(
                not ({r[field] for r in dev} & {r[field] for r in held}),
                "split_identifiers",
                f"{table}:{field}",
            )
    check(
        len(rows["patients"]) == 16
        and sum(not p["source_has_medication_history"] for p in rows["patients"]) == 4,
        "source_selection",
        "12 medication histories + 4 missing",
    )
    for selected in manifest["selected_sources"]:
        source = Path(manifest["source_directory"]) / selected["file_name"]
        check(
            source.is_file() and sha(source) == selected["sha256"],
            "source_hash",
            selected["sha256"],
        )
    for r in rows["source_map"]:
        check(r["demo_id"] in byid, "source_map_target", r["id"])
        check(
            not set(r["retained_fields"]) & set(r["omitted_fields"]),
            "source_map_fields",
            r["id"],
        )
    # Enforce schema fail-closed behavior with intentionally invalid, in-memory rows.
    sample = json.loads(json.dumps(rows["triage_cases"][0]))
    sample.update(
        review_status="approved_for_demo",
        reviewed_at=manifest["demo_now"],
        reviewer_id="test-only",
    )
    check(
        bool(list(Draft202012Validator(defs["triage_cases"]).iter_errors(sample))),
        "schema_negative_control",
        "unresolved approved triage must fail",
    )
    sample = json.loads(json.dumps(rows["expected_notes"][0]))
    sample["state"] = "signed"
    check(
        bool(list(Draft202012Validator(defs["expected_notes"]).iter_errors(sample))),
        "schema_negative_control",
        "unsigned signed-note must fail",
    )
    for r in rows["pages"]:
        check(
            not re.search(r"\b\d{10,14}\b|\b\d{3}-\d{2}-\d{4}\b", r["visible_text"]),
            "identifier_screen",
            r["id"],
        )
    blockers = [
        "Clinical policy, routes, urgent wording, normalization and medicine comparison labels have no reviewer sign-off.",
        "No approved routine specialties: three-doctor routine triage shortlists remain unresolved.",
        "No genuine clinician signatures or publishable Medication Plan; positive signed workflow cases await review.",
        "Holdouts are separated and hashed locally, but the same generator authored both splits; semantic template independence and controlled release are not established.",
        "Synthea original download/release/license review is unresolved; source-derived package is private and not cleared for redistribution.",
        "Audio files contain silence for transport/retention tests, not spoken consultation audio; no deletion job has been run.",
        "No application run: latency, intake under 60 seconds, accuracy, costs, booking contention and notification delivery remain unmeasured.",
        "Override policy, caps, intake limit and role permissions are authored assumptions awaiting engineering/security approval.",
        "PNG prescription fixtures are clean renders; real OCR and noisy scan performance are not validated.",
    ]
    report = {
        "schema_version": "mvp1.v1",
        "validated_at_demo_clock": manifest["demo_now"],
        "structural_pass": not errors,
        "evaluation_ready": False,
        "jsonl_rows": sum(map(len, rows.values())),
        "evaluation_cases": sum(len(rows[t]) for t in GOLD),
        "checks": dict(checks),
        "errors": errors,
        "readiness_blockers": blockers,
        "actual_runtime_metrics": None,
        "clinical_approved_case_count": sum(
            r["review_status"] == "approved_for_demo" for t in GOLD for r in rows[t]
        ),
    }
    dump(OUT / "validation_report.json", report)
    lines = [
        "# MVP 1 coverage and readiness",
        "",
        f'Generated {report["evaluation_cases"]} evaluation cases. Structural validation: **'
        + ("PASS" if not errors else "FAIL")
        + "**. Clinical/evaluation readiness: **PENDING**.",
        "",
        "| Set | Development | Held out | Total |",
        "|---|---:|---:|---:|",
    ]
    for t, c in manifest["split_counts"].items():
        lines.append(
            f'| {t} | {c["development"]} | {c["held_out_evaluation"]} | {sum(c.values())} |'
        )
    lines += [
        "",
        "All count targets are met; clinical gold and actual positive signed/publication outputs remain pending. All 168 cases are draft/review-pending, not approved acceptance labels.",
        "",
        "## Linked master fixtures",
        "",
    ] + [f"- {t}: {len(rs)}" for t, rs in rows.items() if t not in GOLD]
    lines += ["", "## Open acceptance gates", ""] + ["- " + b for b in blockers]
    lines += [
        "",
        "## Source transformations",
        "",
        "Sixteen distinct living Synthea histories selected with the recorded seed: 12 with medication requests, four without. Source hashes and resource IDs resolve in the private source map. Rendered reports preserve historical encounter status/time and embedded note section headings only. Diagnosis, actual drug names, dosing, source identities and original narrative are omitted. Prescription appendices, current-use confirmations and consultations are authored fictional fixtures, not extracted clinical facts.",
        "",
        "## Workflow coverage",
        "",
        "Direct booking includes directory filters, inactive doctor, no/stale slots, selection, confirmation, retry, contention and override. Triage contains 16 routine candidates, eight urgent/near-miss candidates, two mixed/conflicting, two unclear and two out-of-scope requests; these are authoring intentions, not validated clinical classifications. Q&A includes owned/multi-page citations, missing/conflicting evidence, consent failures, dose/diagnosis handoff, uncertainty and injection. Intake uses explicit fault injection for oversized, MIME, scan, corruption and ownership paths.",
        "",
        "Scribe has 40 distinct scenario IDs covering missing sections, speaker provenance, ambiguous/negated/retracted medicines, corrections, rejection, stock, signature/notification contracts and retention. All final notes remain unsigned. Medication cases include proposed Start/Continue/Changed/Stop intent and unresolved/unsigned/ambiguous negatives; patient wording is withheld throughout. Platform cases exercise roles, consent, scope, injection, caps, tool failure, trace redaction, immutable-note and deletion contracts.",
        "",
        "## Evidence and measurements",
        "",
        "Validation proves package integrity, links, spans and static constraints only. It does not prove the application implements these behaviors. No red-flag recall, specialty accuracy, faithfulness, latency, cost, deletion, notification or signed-note result is reported as achieved.",
        "",
        "## Split handling",
        "",
        "Development files are at the package root; held-out files live under held_out_evaluation/ with owner-only local permissions and a hash seal. Both are reproducible from one generator and use shared master fixtures. Distinct family/template/author identifiers do not establish independent human authorship or semantic independence. Assign an independent author and revise holdout wording before treating this as unseen evaluation evidence.",
    ]
    (OUT / "coverage.md").write_text("\n".join(lines) + "\n")
    if errors:
        print(
            json.dumps(
                {"structural_pass": False, "errors": errors, "seal_updated": False},
                indent=2,
            )
        )
        return 1
    # Bind all packaged assets, JSONL, schemas and reports. Manifest and seal exclude themselves to avoid circular hashing.
    files = {
        str(p.relative_to(OUT)): sha(p)
        for p in sorted(OUT.rglob("*"))
        if p.is_file()
        and p.name not in ["manifest.json", "seal.json"]
        and not any(part.startswith(".") for part in p.relative_to(OUT).parts)
    }
    manifest["files"] = files
    manifest["validation_report_sha256"] = files["validation_report.json"]
    manifest["evaluation_ready"] = False
    dump(OUT / "manifest.json", manifest)
    seal = {
        "status": "local_hash_seal_not_independent_evaluation_release",
        "demo_now": manifest["demo_now"],
        "files": {
            k: v for k, v in files.items() if k.startswith("held_out_evaluation/")
        },
        "manifest_sha256": sha(OUT / "manifest.json"),
        "reviewer_id": None,
        "reviewed_at": None,
    }
    dump(OUT / "held_out_evaluation/seal.json", seal)
    (OUT / "held_out_evaluation/seal.json").chmod(0o600)
    print(
        json.dumps(
            {
                "structural_pass": not errors,
                "checks": sum(checks.values()),
                "errors": errors,
                "evaluation_cases": report["evaluation_cases"],
                "evaluation_ready": False,
            },
            indent=2,
        )
    )
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
