"""Versioned, authored development cases; never modifies v1/v1.1 or reserved cases."""

import hashlib, json, textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "data/synthetic/mvp1/v1.2"
VERSION = "mvp1.v1.2"


def spec():
    return json.loads((PACKAGE / "cases.json").read_text())


def meta():
    return {
        "schema_version": VERSION,
        "synthetic": True,
        "source_kind": "authored_clinical_example",
        "source_ref": "data/synthetic/mvp1/v1.2/cases.json",
        "review_status": "needs_clinician_review",
        "clinical_approved": False,
    }


def span(text, quote, document_id, page, page_id):
    start = text.index(quote)
    return {
        "doc_id": document_id,
        "page": page,
        "page_id": page_id,
        "quote": quote,
        "start": start,
        "end": start + len(quote),
    }


def lines_page(lines):
    return "\n".join(
        part
        for line in lines
        for part in textwrap.wrap(
            line, width=88, break_long_words=False, break_on_hyphens=False
        )
        or [""]
    )


def records(data):
    result = []
    for index, patient in enumerate(data["patients"], 101):
        cases = [c for c in data["cases"] if c["patient_id"] == patient["id"]]
        summary = []
        for case in cases:
            summary.append(
                lines_page(
                    [
                        "SAHYOG CARE | VISIT SUMMARY",
                        f"Patient: {patient['display_name']} | Age: {patient['age_years']} | {patient['sex']}",
                        f"Date: {case['visit_date']} | Clinician: {case['clinician']}",
                        "Source encounter status: finished",
                        f"Recorded condition: {case['condition']}",
                        f"History: {case['history']}",
                        "Observations:",
                        *case["observations"],
                        f"Recorded medicine: {case['generic']} {case['strength']} ({case['form']})",
                        f"Recorded schedule: {case['recorded_schedule']}",
                        f"Recorded duration: {case['recorded_duration']}",
                        f"Follow-up: {case['follow_up']}",
                        "Source references: " + ", ".join(case["source_ids"]),
                        "Synthetic training record | Clinical review pending | Not for dispensing",
                    ]
                )
            )
        rx = [
            "SAHYOG CARE | PRESCRIPTION RECORD",
            f"Patient: {patient['display_name']}",
            f"Date: {cases[0]['visit_date']} | Clinician: {cases[0]['clinician']}",
            "Authored historical record; no real prescription or signature.",
        ]
        for line, case in enumerate(cases, 1):
            rx.extend(
                [
                    f"Line {line}: {case['generic']}",
                    f"Strength: {case['strength']}",
                    f"Timing: {case['recorded_schedule']}",
                    f"Duration: {case['recorded_duration']}",
                ]
            )
        rx.extend(
            ["Synthetic training record | Clinical review pending | Not for dispensing"]
        )
        result.extend(
            [
                {
                    "id": f"document-{index}",
                    "patient_id": patient["id"],
                    "title": " & ".join(c["condition"] for c in cases)
                    + " — visit summary",
                    "pages": summary,
                    "asset_path": f"assets/visit-{index}.pdf",
                    "document_type": "visit_summary",
                },
                {
                    "id": f"rx-document-{index}",
                    "patient_id": patient["id"],
                    "title": patient["display_name"] + " — prescription record",
                    "pages": [lines_page(rx)],
                    "asset_path": f"assets/prescription-{index}.pdf",
                    "document_type": "prescription",
                    "cases": cases,
                },
            ]
        )
    return result


def apply(projection):
    data = spec()
    tables = projection["tables"]

    def row(kind, id):
        return next(r for r in tables[kind] if r["id"] == id)

    for patient in data["patients"]:
        row("patients", patient["id"]).update(
            display_name=patient["display_name"], presentation_version=VERSION
        )
    for doctor, name in zip(tables["doctors"], data["doctors"]):
        doctor.update(
            display_name=name,
            credential_label="General medicine · Synthetic profile",
            presentation_version=VERSION,
        )
    for clinic, name in zip(tables["clinics"], data["clinics"]):
        clinic.update(name=name, presentation_version=VERSION)
    for specialty in tables["specialties"]:
        specialty.update(display_name="General medicine", presentation_version=VERSION)
    # Retain old IDs/text/assets for old citations, uploads and signed-note provenance.
    # They remain available through their original API IDs; current patient lists use v1.2.
    for document in tables["documents"]:
        document.update(archived=True, presentation_version=VERSION)
    for document in records(data):
        raw = (PACKAGE / document["asset_path"]).read_bytes()
        tables["documents"].append(
            {
                **meta(),
                **{
                    k: document[k]
                    for k in [
                        "id",
                        "patient_id",
                        "title",
                        "asset_path",
                        "document_type",
                    ]
                },
                "sha256": hashlib.sha256(raw).hexdigest(),
                "size_bytes": len(raw),
                "mime": "application/pdf",
                "page_count": len(document["pages"]),
                "intake_status": "ready",
                "authenticity": "not_assessed",
            }
        )
        for number, text in enumerate(document["pages"], 1):
            page_id = document["id"] + "-page-" + str(number)
            tables["pages"].append(
                {
                    **meta(),
                    "id": page_id,
                    "document_id": document["id"],
                    "page_number": number,
                    "visible_text": text,
                    "text_sha256": hashlib.sha256(text.encode()).hexdigest(),
                    "evidence_spans": [
                        span(text, line, document["id"], number, page_id)
                        for line in text.splitlines()
                        if line
                    ],
                }
            )
        if document["document_type"] == "prescription":
            fields = []
            text = document["pages"][0]
            page_id = document["id"] + "-page-1"
            for line, case in enumerate(document["cases"], 1):
                for field, key in [
                    ("medicine_name", "generic"),
                    ("strength", "strength"),
                    ("timing", "recorded_schedule"),
                    ("duration", "recorded_duration"),
                ]:
                    value = case[key]
                    uncertain = field == "duration" and value.startswith(
                        "Not specified"
                    )
                    fields.append(
                        {
                            "field": field,
                            "value": None if uncertain else value,
                            "line_id": document["id"] + "-line-" + str(line),
                            "medicine_id": case["medicine_id"],
                            "evidence": span(text, value, document["id"], 1, page_id),
                            "uncertainty": uncertain,
                        }
                    )
            tables["prescription_projections"].append(
                {
                    **meta(),
                    "id": document["id"],
                    "document_id": document["id"],
                    "mode": "deterministic_authored_record_no_OCR",
                    "fields": fields,
                }
            )
    tables["clinical_cases"] = [{**meta(), **case} for case in data["cases"]]
    tables["pharmacy_catalog"] = [
        {
            **meta(),
            "id": c["medicine_id"],
            "generic_name": c["generic"],
            "strength": c["strength"],
            "form": c["form"],
            "condition_example": c["condition"],
            "source_ids": c["source_ids"],
            "brand": None,
            "substitution_allowed": False,
        }
        for c in data["cases"]
    ]
    tables["clinical_sources"] = [
        {**s, "accessed_at": "2026-10-29"} for s in data["sources"]
    ]
    # New versioned clinical sources preserve all old transcript and medicine citations.
    turns = [
        (
            "patient",
            "I am here to review my diabetes and blood pressure records. I report taking metformin.",
        ),
        (
            "doctor",
            "Objective: HbA1c 7.2 percent, eGFR 98, blood pressure 134/82 mmHg in the supplied record.",
        ),
        (
            "doctor",
            "Assessment: established type 2 diabetes and essential hypertension, as documented in the supplied history.",
        ),
        (
            "doctor",
            "Plan: reconcile the outside prescription and arrange follow-up laboratory and blood pressure review.",
        ),
        (
            "doctor",
            "Draft for review: metformin hydrochloride 500 mg. Timing and duration are not restated in this consultation.",
        ),
        (
            "doctor",
            "No medication change or dispensing authorisation is issued by this training consultation.",
        ),
    ]
    transcript = {
        **meta(),
        "id": "transcript-natural-001",
        "patient_id": "patient-001",
        "encounter_id": "encounter-001",
        "provenance": "authored_script_not_recorded_speech",
        "turns": [
            {
                "id": "natural-turn-" + str(i),
                "speaker": speaker,
                "text": text,
                "start_ms": (i - 1) * 5000,
                "end_ms": i * 5000,
            }
            for i, (speaker, text) in enumerate(turns, 1)
        ],
    }
    tables["transcripts"].append(transcript)

    def evidence(index, quote=None):
        turn = transcript["turns"][index - 1]
        quote = quote or turn["text"]
        start = turn["text"].index(quote)
        return {
            "transcript_id": transcript["id"],
            "turn_id": turn["id"],
            "quote": quote,
            "start": start,
            "end": start + len(quote),
        }

    note = {
        **row("expected_notes", "note-001"),
        **meta(),
        "id": "note-natural-001",
        "stock_flag": "unknown",
        "stock_id": "stock-natural-001",
        "soap": {
            key: {"value": turns[i - 1][1], "evidence": evidence(i)}
            for key, i in [
                ("subjective", 1),
                ("objective", 2),
                ("assessment_as_stated", 3),
                ("plan_as_stated", 4),
            ]
        },
        "medicine_drafts": [
            {
                "medicine_id": "medicine-metformin-ir-500",
                "name": {
                    "value": "metformin hydrochloride",
                    "evidence": evidence(5, "metformin hydrochloride"),
                },
                "dose": {"value": "500 mg", "evidence": evidence(5, "500 mg")},
                "timing": None,
                "duration": None,
                "uncertainty": False,
            }
        ],
    }
    note.pop("inherited_from", None)
    tables["expected_notes"].append(note)
    rxpage = next(p for p in tables["pages"] if p["document_id"] == "rx-document-101")
    prior = span(
        rxpage["visible_text"],
        "Metformin hydrochloride",
        "rx-document-101",
        1,
        rxpage["id"],
    )
    tables["current_medicines"].append(
        {
            **meta(),
            "id": "current-medicine-natural",
            "patient_id": "patient-001",
            "medicine_id": "medicine-metformin-ir-500",
            "clinician_order": False,
            "taking_status": "patient_confirmed",
            "confirmation_text": "I report taking metformin hydrochloride from my previous prescription. This is a patient report, not a clinician order.",
            "source_line": prior,
        }
    )
    tables["medication_plans"].append(
        {
            **meta(),
            "id": "medication-plan-natural",
            "prior_line_ref": prior,
            "patient_visible": False,
            "patient_instructions": None,
        }
    )
    tables["stock"].append(
        {
            **meta(),
            "id": "stock-natural-001",
            "clinic_id": "clinic-001",
            "medicine_id": "medicine-metformin-ir-500",
            "flag": "unknown",
            "quantity": None,
            "as_of": None,
        }
    )
    row("encounters", "encounter-001").update(
        presentation_version=VERSION,
        transcript_id=transcript["id"],
        note_template_id=note["id"],
        prescription_id="rx-document-101",
        current_medicine_id="current-medicine-natural",
        medication_plan_id="medication-plan-natural",
    )
    projection.update(presentation_version=VERSION, clinical_case_count=4)
    return projection


def render():
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.lib.colors import HexColor

    PACKAGE.joinpath("assets").mkdir(exist_ok=True)
    for record in records(spec()):
        canvas = Canvas(
            str(PACKAGE / record["asset_path"]), pagesize=(595, 842), invariant=1
        )
        canvas.setTitle(record["title"])
        canvas.setAuthor("Sahyog Care synthetic dataset")
        for number, text in enumerate(record["pages"], 1):
            canvas.setFillColor(HexColor("#294f48"))
            canvas.rect(0, 790, 595, 52, fill=1, stroke=0)
            canvas.setFillColor(HexColor("#ffffff"))
            canvas.setFont("Helvetica-Bold", 15)
            canvas.drawString(42, 810, "sahyog care")
            canvas.setFillColor(HexColor("#23332f"))
            canvas.setFont("Helvetica", 10)
            y = 758
            for line in text.splitlines():
                assert y > 70, "Page overflow"
                canvas.drawString(42, y, line)
                y -= 18
            canvas.setFont("Helvetica", 8)
            canvas.drawString(
                42,
                40,
                f"{record['id']} | Page {number} | Authored synthetic record; no clinical approval",
            )
            canvas.showPage()
        canvas.save()
    manifest = {
        str(p.relative_to(PACKAGE)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(PACKAGE.glob("assets/*.pdf"))
    }
    (PACKAGE / "manifest.json").write_text(
        json.dumps(
            {"version": VERSION, "clinical_approved": False, "files": manifest},
            indent=2,
        )
        + "\n"
    )
    print("Created 4 authored clinical PDFs; v1/v1.1 unchanged.")


if __name__ == "__main__":
    render()
