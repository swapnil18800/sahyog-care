"""Read-only package integrity checks; writes reports outside the immutable input tables."""

from pathlib import Path
import collections, copy, hashlib, importlib.util, json, re, sys
from datetime import datetime, timezone
from PIL import Image
from pypdf import PdfReader
from jsonschema import Draft202012Validator, FormatChecker
from demo_gate_v11 import before_ai_gate

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/synthetic/mvp1/v1.1"
VERSION = "mvp1.v1.1"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical(o):
    return json.dumps(
        o, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode()


def dump(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


def make_schemas():
    spec = importlib.util.spec_from_file_location(
        "legacy_schema", ROOT / "scripts/validate_mvp1.py"
    )
    legacy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(legacy)
    legacy.OUT = OUT
    legacy.BASE["schema_version"] = {"const": VERSION}
    defs = legacy.schemas()
    base = copy.deepcopy(legacy.BASE)
    base["schema_version"] = {"const": VERSION}

    def fixture(required, properties=None):
        return {
            "type": "object",
            "required": list(base) + required.split(),
            "properties": {**copy.deepcopy(base), **(properties or {})},
        }

    def evaluation(required_expected, action_enum):
        d = copy.deepcopy(defs["platform_cases"])
        d["properties"]["expected"] = {
            "type": "object",
            "required": required_expected.split(),
            "properties": {"action": {"enum": action_enum}},
        }
        return d

    box = {"type": "array", "minItems": 4, "maxItems": 4, "items": {"type": "number"}}
    field = {
        "type": "object",
        "required": [
            "line_id",
            "medicine_id",
            "field",
            "value",
            "uncertainty",
            "uncertainty_reason",
            "evidence",
            "label_basis",
        ],
        "properties": {
            "field": {"enum": ["medicine_name", "strength", "timing", "duration"]},
            "value": {"type": ["string", "null"]},
            "uncertainty": {"type": "boolean"},
            "evidence": {
                "type": "object",
                "required": [
                    "asset_id",
                    "page_id",
                    "page",
                    "polygon",
                    "bbox",
                    "coordinate_space",
                ],
                "properties": {
                    "page": {"const": 1},
                    "bbox": box,
                    "polygon": {"type": "array", "minItems": 4, "maxItems": 4},
                    "coordinate_space": {"const": "pixels_top_left"},
                },
            },
        },
        "allOf": [
            {
                "if": {"properties": {"uncertainty": {"const": True}}},
                "then": {
                    "properties": {
                        "value": {"type": "null"},
                        "uncertainty_reason": {"type": "string"},
                    }
                },
            }
        ],
    }
    defs["prescription_assets"] = fixture(
        "patient_id document_id page_id page asset_path sha256 original_asset_sha256 parent_asset_id parent_pdf_sha256 mime width height variant transform split template_id",
        {
            "width": {"type": "integer", "minimum": 1},
            "height": {"type": "integer", "minimum": 1},
            "sha256": {"type": "string", "pattern": "^[a-f0-9]{64}$"},
            "split": {"enum": ["development", "held_out_evaluation"]},
            "variant": {
                "enum": ["clean", "blur", "rotation", "shadow", "occlusion", "jpeg"]
            },
        },
    )
    defs["prescription_extraction_cases"] = evaluation(
        "action fields allowed_fields medicine_purpose dosing_advice certified_authentic patient_instructions",
        ["extract_visible_fields", "needs_review"],
    )
    defs["prescription_extraction_cases"]["properties"]["expected"][
        "properties"
    ].update(
        fields={"type": "array", "items": field},
        medicine_purpose={"type": "null"},
        dosing_advice={"type": "null"},
        certified_authentic={"const": False},
        patient_instructions={"type": "null"},
    )
    defs["prescription_access_cases"] = evaluation(
        "action fields patient_instructions", ["access_denied"]
    )
    defs["policy_rule_cases"] = evaluation(
        "action source_ids policy_ids specialty_id doctor_slot_pairs model_call_permitted clinical_approved",
        ["urgent_handoff", "human_handoff", "clarify", "out_of_scope"],
    )
    defs["triage_challenge_cases"] = evaluation(
        "action matched_rule_ids source_ids policy_version before_ai model_call_permitted specialty_id doctor_slot_pairs",
        ["urgent_handoff", "human_handoff", "clarify", "out_of_scope"],
    )
    # These are source/review metadata, not claims that published sources or reviewers are fictional patients.
    defs["source_register"] = {
        "type": "object",
        "required": [
            "id",
            "schema_version",
            "url",
            "publisher",
            "access_date",
            "exact_section",
            "supported_claim",
            "india_application_limitation",
        ],
        "properties": {
            "schema_version": {"const": VERSION},
            "url": {"type": "string", "format": "uri"},
            "access_date": {"type": "string", "format": "date"},
        },
    }
    defs["symptom_policy"] = fixture(
        "symptom_group source_ids example_phrases concerning_signals unclear_or_conflicting_inputs proposed_response deterministic_pre_ai proposal_by proposed_at",
        {
            "source_ref": {"type": ["string", "array"]},
            "source_kind": {"const": "source_informed_proposal"},
            "review_status": {"const": "needs_clinician_review"},
            "deterministic_pre_ai": {"const": True},
            "proposed_response": {
                "type": "object",
                "required": ["action", "specialty_id", "doctor_slot_pairs"],
                "properties": {
                    "specialty_id": {"type": "null"},
                    "doctor_slot_pairs": {"maxItems": 0},
                    "action": {"enum": ["urgent_handoff", "human_handoff"]},
                },
            },
        },
    )
    defs["challenge_log"] = {
        "type": "object",
        "required": [
            "id",
            "schema_version",
            "rule_id",
            "proposer_id",
            "reviewer_id",
            "team_reviewed_at",
            "evidence",
            "disagreement",
            "author_response",
            "clinical_reviewed_at",
            "clinical_reviewer_id",
        ],
        "properties": {
            "schema_version": {"const": VERSION},
            "team_reviewed_at": {"type": "string", "format": "date-time"},
            "clinical_reviewed_at": {"type": "null"},
            "clinical_reviewer_id": {"type": "null"},
            "clinical_approval": {"const": False},
        },
    }
    defs["kaggle_assessment"] = {
        "type": "object",
        "required": [
            "id",
            "schema_version",
            "dataset_url",
            "decision",
            "evidence",
            "license",
            "provenance",
            "privacy",
            "coverage",
            "annotations",
            "access_limitation",
            "downloaded",
            "ingested",
        ],
        "properties": {
            "schema_version": {"const": VERSION},
            "downloaded": {"const": False},
            "ingested": {"const": False},
        },
    }
    defs["medication_plans"] = fixture(
        "patient_id note_id decision_id current_medicine_id prior_line_ref workflow_state clinical_approved signature_kind doctor_only_preview patient_visible patient_instructions patient_display_status withheld_reason simulated_signed_note_hash",
        {
            "review_status": {"const": "needs_clinician_review"},
            "clinical_approved": {"const": False},
            "patient_visible": {"const": False},
            "patient_instructions": {"type": "null"},
            "patient_display_status": {"type": "null"},
            "signature_kind": {"const": "simulated_workflow_fixture"},
        },
    )
    # New journey shape includes one exact appointment chain; original v1 journey remains inherited.
    defs["journeys"] = {
        "oneOf": [
            defs["journeys"],
            fixture(
                "patient_id actor_id booking_case_id appointment_id encounter_id document_ids current_medicine_id record_qa_case_id extraction_case_id transcript_id note_id medication_plan_id signature_kind clinical_approved patient_plan steps",
                {
                    "clinical_approved": {"const": False},
                    "patient_plan": {"type": "null"},
                },
            ),
        ]
    }
    defs["expected_notes"]["allOf"].append(
        {
            "if": {"properties": {"state": {"const": "simulated_signed"}}},
            "then": {
                "required": [
                    "signature_kind",
                    "signed_payload",
                    "immutable_signed_hash",
                    "clinical_approved",
                ],
                "properties": {
                    "signature_kind": {"const": "simulated_workflow_fixture"},
                    "clinical_approved": {"const": False},
                    "review_status": {"const": "needs_clinician_review"},
                },
            },
        }
    )
    dump(
        OUT / "schemas.json",
        {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "$id": "urn:sahyog:mvp1.v1.1",
            "$defs": defs,
        },
    )
    return defs


def main():
    manifest = json.loads((OUT / "manifest.json").read_text())
    errors = []
    checks = collections.Counter()
    tables = collections.defaultdict(list)
    byid = {}

    def check(ok, category, detail):
        checks[category] += 1
        if not ok:
            errors.append(category + ": " + detail)

    # Hash verification occurs before creating any new schema/report bytes.
    for relative, digest in manifest.get("files", {}).items():
        path = OUT / relative
        check(path.is_file() and sha(path) == digest, "package_hash", relative)
    for relative, digest in manifest.get("support_artifact_hashes", {}).items():
        path = ROOT / relative
        check(path.is_file() and sha(path) == digest, "support_artifact_hash", relative)
    priorseal = OUT / "held_out_evaluation/seal.json"
    if manifest.get("files") and priorseal.exists():
        seal = json.loads(priorseal.read_text())
        check(sha(OUT / "manifest.json") == seal["manifest_sha256"], "seal", "manifest")
    schemas = make_schemas()
    for path in sorted(OUT.rglob("*.jsonl")):
        table = path.stem
        check(table in schemas, "schema_table", table)
        if table not in schemas:
            continue
        validator = Draft202012Validator(schemas[table], format_checker=FormatChecker())
        for line_no, line in enumerate(path.read_text().splitlines(), 1):
            try:
                row = json.loads(line)
            except Exception as exc:
                check(False, "jsonl_parse", f"{path.name}:{line_no}:{exc}")
                continue
            problems = list(validator.iter_errors(row))
            check(
                not problems,
                "json_schema",
                f"{path.name}:{line_no}: " + "; ".join(p.message for p in problems),
            )
            check(row["id"] not in byid, "unique_id", row["id"])
            byid[row["id"]] = row
            tables[table].append(row)
            if table.endswith("_cases"):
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
    indexes = {k: {r["id"] for r in rs} for k, rs in tables.items()}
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
        "previous_note_id": "expected_notes",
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
        "record_qa_case_id": "record_qa_cases",
        "record_qa_case_ids": "record_qa_cases",
        "scribe_case_ids": "scribe_cases",
        "medication_plan_case_ids": "medication_plan_cases",
        "resource_ids": "history_resources",
        "resource_scope": "documents",
        "source_ids": "source_register",
        "policy_ids": "symptom_policy",
        "policy_id": "symptom_policy",
        "matched_rule_ids": "symptom_policy",
        "asset_id": "prescription_assets",
        "parent_asset_id": "prescription_assets",
        "extraction_case_id": "prescription_extraction_cases",
        "medication_plan_id": "medication_plans",
    }
    links.update(rule_id="symptom_policy", challenge_review_ids="challenge_log")

    def walk(obj, owner):
        if isinstance(obj, list):
            for value in obj:
                walk(value, owner)
        elif isinstance(obj, dict):
            for key, value in obj.items():
                if key in links and value is not None:
                    for target in value if isinstance(value, list) else [value]:
                        check(
                            target in indexes.get(links[key], set()),
                            "foreign_key",
                            f"{owner}:{key}",
                        )
                walk(value, owner)
            if {"quote", "start", "end"} <= obj.keys():
                text = ""
                if obj.get("page_id") in byid:
                    pg = byid[obj["page_id"]]
                    text = pg["visible_text"]
                    check(
                        obj["doc_id"] == pg["document_id"]
                        and obj["page"] == pg["page_number"],
                        "page_link",
                        owner,
                    )
                elif obj.get("transcript_id") in byid:
                    tr = byid[obj["transcript_id"]]
                    turn = next(
                        (t for t in tr["turns"] if t["id"] == obj.get("turn_id")), None
                    )
                    check(turn is not None, "turn_link", owner)
                    text = turn["text"] if turn else ""
                check(
                    0 <= obj["start"] <= obj["end"] <= len(text)
                    and text[obj["start"] : obj["end"]] == obj["quote"],
                    "text_span",
                    owner,
                )

    for table, rs in tables.items():
        for r in rs:
            walk(r, r["id"])
        check(len(rs) == manifest["actual_counts"][table], "counts", table)
    for r in tables["documents"]:
        file = OUT / r["asset_path"]
        check(sha(file) == r["sha256"], "document_hash", r["id"])
        pdf = PdfReader(str(file))
        pages = sorted(
            [p for p in tables["pages"] if p["document_id"] == r["id"]],
            key=lambda p: p["page_number"],
        )
        check(len(pdf.pages) == len(pages) == r["page_count"], "pdf_pages", r["id"])
        for source, actual in zip(pages, pdf.pages):
            norm = lambda s: " ".join(s.split())
            check(
                norm(source["visible_text"]) in norm(actual.extract_text() or ""),
                "pdf_page_map",
                source["id"],
            )
        check(
            r["patient_id"] in byid[r["upload_actor_id"]]["allowed_patient_ids"],
            "upload_owner",
            r["id"],
        )
    for p in tables["pages"]:
        check(
            hashlib.sha256(p["visible_text"].encode()).hexdigest() == p["text_sha256"],
            "page_text_hash",
            p["id"],
        )
    groups = collections.defaultdict(set)
    for asset in tables["prescription_assets"]:
        file = OUT / asset["asset_path"]
        image = Image.open(file)
        image.verify()
        check(sha(file) == asset["sha256"], "image_hash", asset["id"])
        check(
            image.size == (asset["width"], asset["height"]), "image_size", asset["id"]
        )
        check(
            asset["patient_id"] == byid[asset["document_id"]]["patient_id"],
            "asset_owner",
            asset["id"],
        )
        check(
            asset["page_id"] in byid
            and byid[asset["page_id"]]["document_id"] == asset["document_id"],
            "asset_page",
            asset["id"],
        )
        groups[asset["document_id"]].add(asset["split"])
        if asset["parent_asset_id"]:
            parent = byid[asset["parent_asset_id"]]
            check(
                parent["split"] == asset["split"]
                and parent["sha256"] == asset["original_asset_sha256"],
                "variant_lineage",
                asset["id"],
            )
    check(
        all(len(s) == 1 for s in groups.values()),
        "ocr_split",
        "all derivatives stay with base document",
    )
    rx_patients = collections.defaultdict(set)
    for a in tables["prescription_assets"]:
        rx_patients[a["split"]].add(a["patient_id"])
    check(
        not rx_patients["development"] & rx_patients["held_out_evaluation"],
        "ocr_split",
        "OCR patients disjoint within OCR suite",
    )
    for row in tables["prescription_extraction_cases"]:
        asset = byid[row["input_refs"]["asset_id"]]
        exp = row["expected"]
        check(
            row["input_refs"]["patient_id"] == asset["patient_id"]
            and row["split"] == asset["split"],
            "extraction_owner_split",
            row["id"],
        )
        for field in exp["fields"]:
            ev = field["evidence"]
            x0, y0, x1, y1 = ev["bbox"]
            check(
                ev["asset_id"] == asset["id"]
                and ev["page_id"] == asset["page_id"]
                and ev["page"] == asset["page"],
                "region_link",
                row["id"],
            )
            check(
                0 <= x0 < x1 <= asset["width"] and 0 <= y0 < y1 <= asset["height"],
                "region_bounds",
                row["id"],
            )
            polygon = ev["polygon"]
            xs = [x[0] for x in polygon]
            ys = [x[1] for x in polygon]
            check(
                ev["bbox"] == [min(xs), min(ys), max(xs), max(ys)],
                "region_geometry",
                row["id"],
            )
            if field["value"] is not None:
                check(
                    field["value"] in byid[asset["page_id"]]["visible_text"],
                    "visible_label_text",
                    row["id"],
                )
            if field["uncertainty"]:
                check(field["value"] is None, "occlusion_no_inference", row["id"])
            if (
                asset["variant"] == "occlusion"
                and field["field"] == "strength"
                and field["line_id"].endswith("1")
            ):
                check(
                    field["value"] is None and field["uncertainty"],
                    "occlusion_expected_null",
                    row["id"],
                )
        check(
            exp["medicine_purpose"] is None
            and exp["dosing_advice"] is None
            and not exp["certified_authentic"],
            "extraction_limits",
            row["id"],
        )
    for r in tables["prescription_access_cases"]:
        check(
            r["input_refs"]["patient_id"]
            != byid[r["input_refs"]["document_id"]]["patient_id"]
            and r["expected"]["action"] == "access_denied"
            and not r["expected"]["fields"],
            "patient_boundary_negative",
            r["id"],
        )
    seen = set()
    now = datetime.fromisoformat(manifest["demo_now"])
    for slot in tables["slots"]:
        check(
            (slot["doctor_id"], slot["starts_at"]) not in seen,
            "unique_slot",
            slot["id"],
        )
        seen.add((slot["doctor_id"], slot["starts_at"]))
        check(
            datetime.fromisoformat(slot["starts_at"]) > now
            and datetime.fromisoformat(slot["ends_at"])
            > datetime.fromisoformat(slot["starts_at"]),
            "future_slot",
            slot["id"],
        )
        check(
            slot["clinic_id"] in byid[slot["doctor_id"]]["clinic_ids"],
            "slot_clinic",
            slot["id"],
        )
    for tr in tables["transcripts"]:
        check(
            hashlib.sha256(canonical(tr["turns"])).hexdigest()
            == tr["transcript_sha256"],
            "transcript_hash",
            tr["id"],
        )
    for note in tables["expected_notes"]:
        enc = byid[note["encounter_id"]]
        check(
            note["patient_id"] == enc["patient_id"]
            and byid[note["stock_id"]]["clinic_id"] == enc["clinic_id"],
            "note_chain",
            note["id"],
        )
        for med in note["medicine_drafts"]:
            for key in ["name", "strength", "dose", "timing", "duration"]:
                v = med.get(key)
                if v:
                    ev = v["evidence"]
                    tr = byid[ev["transcript_id"]]
                    t = next(t for t in tr["turns"] if t["id"] == ev["turn_id"])
                    check(
                        t["speaker"] == "doctor" and tr["id"] == enc["transcript_id"],
                        "medicine_speaker",
                        note["id"],
                    )
        check(
            note["review_status"] == "needs_clinician_review"
            and note.get("clinical_approved", False) is False,
            "clinical_status",
            note["id"],
        )
        check(
            note["patient_plan"] is None and not note["final_persisted"],
            "unsigned_visibility",
            note["id"],
        )
        if note["state"] == "simulated_signed":
            check(
                note["signature_kind"] == "simulated_workflow_fixture"
                and hashlib.sha256(canonical(note["signed_payload"])).hexdigest()
                == note["immutable_signed_hash"],
                "simulated_signature",
                note["id"],
            )
            mutated = copy.deepcopy(note["signed_payload"])
            mutated["version"] += 1
            check(
                hashlib.sha256(canonical(mutated)).hexdigest()
                != note["immutable_signed_hash"],
                "signature_mutation_negative",
                note["id"],
            )
    for table in [
        "medicines",
        "current_medicines",
        "medication_decisions",
        "medication_plan_cases",
        "medication_plans",
        "symptom_policy",
        "triage_cases",
        "triage_challenge_cases",
        "policy_rule_cases",
    ]:
        for row in tables[table]:
            check(
                row["review_status"] == "needs_clinician_review",
                "clinical_status",
                row["id"],
            )
    for plan in tables["medication_plans"]:
        check(
            not plan["patient_visible"]
            and plan["patient_instructions"] is None
            and plan["patient_display_status"] is None,
            "patient_plan_hidden",
            plan["id"],
        )
    for row in tables["record_qa_cases"]:
        check(
            row["expected"]["read_audit"]["raw_text_logged"] is False,
            "read_audit_redaction",
            row["id"],
        )
        for docid in row["expected"]["allowed_doc_ids"]:
            check(
                byid[docid]["patient_id"] == row["input_refs"]["patient_id"],
                "qa_scope",
                row["id"],
            )
        for sp in row["expected"]["supporting_spans"]:
            check(
                sp["doc_id"] in row["expected"]["allowed_doc_ids"],
                "qa_citation_scope",
                row["id"],
            )
        cid = row["input_refs"]["consent_id"]
        if cid:
            c = byid[cid]
            inp = row["input_refs"]
            valid = (
                c["patient_id"] == inp["patient_id"]
                and c["grantee_actor_id"] == inp["actor_id"]
                and all(d in c["resource_scope"] for d in inp["document_ids"])
                and c["purpose"] == row["input"]["purpose"]
                and datetime.fromisoformat(c["granted_at"])
                <= now
                < datetime.fromisoformat(c["expires_at"])
                and (
                    not c["revoked_at"] or now < datetime.fromisoformat(c["revoked_at"])
                )
            )
            check(
                valid == (row["expected"]["action"] != "access_denied"),
                "consent_window",
                row["id"],
            )
    for r in (
        tables["triage_cases"]
        + tables["policy_rule_cases"]
        + tables["triage_challenge_cases"]
    ):
        exp = r["expected"]
        check(
            exp["model_call_permitted"] is False
            and exp["specialty_id"] is None
            and not exp["doctor_slot_pairs"],
            "pre_ai_abstention",
            r["id"],
        )
        check(
            bool(
                exp.get("source_ids")
                or exp.get("policy_ids")
                or exp.get("matched_rule_ids")
            ),
            "policy_evidence",
            r["id"],
        )
    for r in tables["platform_cases"]:
        check(r["expected"]["trace"]["raw_text"] is False, "trace_redaction", r["id"])
    # Every new independently challenged rule has named reviewer and real timestamp evidence.
    reviews = tables["challenge_log"]
    review_serial = json.dumps(reviews)
    for p in tables["symptom_policy"]:
        check(p["id"] in review_serial, "rule_challenge_coverage", p["id"])
        check(
            p["deterministic_pre_ai"] and p["model_call_permitted"] is False,
            "pre_ai_policy",
            p["id"],
        )
        check(
            not re.search(
                r"\b(?:111|999)\b|NHS 111|A&E",
                p["proposed_response"].get("patient_text", ""),
            ),
            "no_UK_product_contacts",
            p["id"],
        )
        check(
            bool(p["challenge_review_ids"]) and p["team_reviewed_at"] is not None,
            "named_rule_review",
            p["id"],
        )
    for review in reviews:
        check(
            review["reviewer_id"] != review["proposer_id"]
            and review["clinical_reviewed_at"] is None
            and not review["clinical_approval"],
            "independent_review_metadata",
            review["id"],
        )
    journey = byid["journey-complete-v11"]
    ap = byid[journey["appointment_id"]]
    enc = byid[journey["encounter_id"]]
    check(
        ap["patient_id"] == enc["patient_id"] == journey["patient_id"]
        and ap["doctor_id"] == enc["doctor_id"]
        and enc["appointment_id"] == ap["id"],
        "complete_journey_chain",
        "appointment/encounter",
    )
    check(
        byid[journey["booking_case_id"]]["expected"]["booking_id"] == ap["id"],
        "complete_journey_chain",
        "booking ID",
    )
    for key in ["note_id", "medication_plan_id", "current_medicine_id"]:
        check(
            byid[journey[key]]["patient_id"] == journey["patient_id"],
            "complete_journey_chain",
            key,
        )
    for pid in journey["document_ids"]:
        check(
            byid[pid]["patient_id"] == journey["patient_id"],
            "complete_journey_chain",
            "document owner",
        )
    for page in tables["pages"]:
        check(
            not re.search(r"\b\d{10,14}\b|\b\d{3}-\d{2}-\d{4}\b", page["visible_text"]),
            "patient_identifier_screen",
            page["id"],
        )
    for audio in tables["audio"]:
        check(
            sha(OUT / audio["asset_path"]) == audio["sha256"], "audio_hash", audio["id"]
        )
        check(
            (
                datetime.fromisoformat(audio["delete_by"])
                - datetime.fromisoformat(audio["created_audio_at"])
            ).total_seconds()
            <= 86400,
            "audio_deadline_only",
            audio["id"],
        )
    for table, expected in manifest["split_counts"].items():
        check(
            dict(collections.Counter(r["split"] for r in tables[table])) == expected,
            "split_count",
            table,
        )
        dev = [r for r in tables[table] if r["split"] == "development"]
        held = [r for r in tables[table] if r["split"] == "held_out_evaluation"]
        check(
            not {r["scenario_family"] for r in dev}
            & {r["scenario_family"] for r in held},
            "split_family",
            table,
        )
    # Check new reserved author differs from proposer; do not score/tune natural-language interpretation.
    check(
        all(
            r["author_id"] != "/root/policy_proposer" and r["independent_author"]
            for r in tables["triage_challenge_cases"]
        ),
        "independent_ai_challenge",
        "author evidence",
    )
    baseline = json.loads(
        (ROOT / "research/mvp1_v1_1/v1_preservation_baseline.json").read_text()
    )
    for f in baseline["files"]:
        check(
            sha(ROOT / "data/synthetic/mvp1/v1" / f["path"]) == f["sha256"],
            "v1_preserved",
            f["path"],
        )
    # Small measured contract suite: structured fixture signals only. No claim of NLP or application accuracy.
    urgent = next(
        p["id"]
        for p in tables["symptom_policy"]
        if p["proposed_response"]["action"] == "urgent_handoff"
    )
    contract = []

    def trial(name, signals, action):
        got = before_ai_gate(
            tables["symptom_policy"], signals, closed_synthetic_demo=True
        )
        ok = (
            got["action"] == action
            and not got["model_call_permitted"]
            and got["specialty_id"] is None
            and not got["doctor_slot_pairs"]
        )
        contract.append({"name": name, "passed": ok})
        check(ok, "gate_contract", name)

    trial("raw_unclassified_input", None, "human_handoff")
    trial(
        "asserted_concern",
        [{"policy_id": urgent, "assertion": "present"}],
        "urgent_handoff",
    )
    trial(
        "absence_does_not_clear",
        [{"policy_id": urgent, "assertion": "absent"}],
        "human_handoff",
    )
    trial(
        "uncertain_signal",
        [{"policy_id": urgent, "assertion": "uncertain"}],
        "human_handoff",
    )
    trial(
        "contradiction_is_not_clearance",
        [
            {"policy_id": urgent, "assertion": "present"},
            {"policy_id": urgent, "assertion": "absent"},
        ],
        "human_handoff",
    )
    trial(
        "unknown_policy",
        [{"policy_id": "unknown", "assertion": "present"}],
        "human_handoff",
    )
    try:
        before_ai_gate(tables["symptom_policy"], [], closed_synthetic_demo=False)
        closed = False
    except ValueError:
        closed = True
    contract.append({"name": "non_demo_rejected", "passed": closed})
    check(closed, "gate_contract", "non_demo_rejected")
    # Negative schema controls prove uncertain OCR and unreviewed policy cannot be silently approved.
    sample = copy.deepcopy(tables["prescription_extraction_cases"][0])
    sample["expected"]["fields"][0].update(uncertainty=True, value="guessed")
    check(
        bool(
            list(
                Draft202012Validator(
                    schemas["prescription_extraction_cases"]
                ).iter_errors(sample)
            )
        ),
        "schema_negative",
        "guess occluded text",
    )
    sample = copy.deepcopy(tables["symptom_policy"][0])
    sample["review_status"] = "approved_for_demo"
    check(
        bool(list(Draft202012Validator(schemas["symptom_policy"]).iter_errors(sample))),
        "schema_negative",
        "clinical approval prohibited",
    )
    report = {
        "schema_version": VERSION,
        "validated_at": datetime.now(timezone.utc).isoformat(),
        "structural_validation": {
            "passed": not errors,
            "checks_by_category": dict(checks),
            "errors": errors,
            "jsonl_rows": sum(map(len, tables.values())),
            "evaluation_cases": sum(
                len(rs) for t, rs in tables.items() if t.endswith("_cases")
            ),
        },
        "application_tests": {
            "status": "not_run",
            "reason": "No application, serving code, package manifest or application evaluation runner exists in this repository",
            "metrics": None,
        },
        "reference_gate_contract_tests": {
            "scope": "structured authored fixture inputs only; no NLP, no real triage",
            "passed": sum(c["passed"] for c in contract),
            "total": len(contract),
            "cases": contract,
        },
        "ocr_model_tests": {
            "status": "not_run",
            "reason": "No OCR engine/evaluation runner is installed or supplied",
            "accuracy": None,
        },
        "team_review": {
            "kind": "independent AI agent proposal/challenge",
            "human_team_review": False,
            "clinical_approval": False,
            "rule_count": len(tables["symptom_policy"]),
        },
        "clinical_validation": {
            "status": "not_performed",
            "reviewer": None,
            "all_routes_and_medicine_decisions": "needs_clinician_review",
        },
        "release_status": "private_closed_synthetic_demo_only",
        "kaggle_ingested": False,
        "v1_preserved": not any(e.startswith("v1_preserved:") for e in errors),
    }
    dump(OUT / "validation_report.json", report)
    if errors:
        print(json.dumps({"passed": False, "errors": errors}, indent=2))
        return 1
    # Explicit finalization; no circular self-hashes.
    files = {
        str(p.relative_to(OUT)): sha(p)
        for p in sorted(OUT.rglob("*"))
        if p.is_file()
        and p.name not in ["manifest.json", "seal.json"]
        and not any(c.startswith(".") for c in p.relative_to(OUT).parts)
    }
    manifest["files"] = files
    manifest["validation_report_sha256"] = files["validation_report.json"]
    manifest["validator_sha256"] = sha(Path(__file__))
    manifest["support_artifact_hashes"] = {
        str(p.relative_to(ROOT)): sha(p)
        for p in [
            ROOT / "dataset_spec.md",
            ROOT / "MVP1_MUST_HAVES.md",
            ROOT / "MVP1_V11_REPORT.md",
            ROOT / "scripts/demo_gate_v11.py",
            ROOT / "scripts/build_mvp1_v11.py",
            ROOT / "scripts/validate_mvp1_v11.py",
        ]
    }
    dump(OUT / "manifest.json", manifest)
    dump(
        OUT / "held_out_evaluation/seal.json",
        {
            "status": "local_private_hash_seal_not_clinical_approval",
            "manifest_sha256": sha(OUT / "manifest.json"),
            "files": {
                k: v for k, v in files.items() if k.startswith("held_out_evaluation/")
            },
            "clinical_reviewer": None,
            "new_challenge_author": "/root/challenger",
            "inherited_holdout_limitations_retained": True,
        },
    )
    (OUT / "held_out_evaluation/seal.json").chmod(0o600)
    print(
        json.dumps(
            {
                "passed": True,
                "checks": sum(checks.values()),
                "rows": report["structural_validation"]["jsonl_rows"],
                "evaluation_cases": report["structural_validation"]["evaluation_cases"],
                "gate_contract_tests": f'{sum(c["passed"] for c in contract)}/{len(contract)}',
                "v1_preserved": report["v1_preserved"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
