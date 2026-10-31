"""Small authored histories grounded in the four existing condition/medicine examples."""

import hashlib, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCES = [
    {
        "id": "nhs-diabetes-monitoring",
        "title": "NHS: Treatment for type 2 diabetes",
        "url": "https://www.nhs.uk/conditions/type-2-diabetes/treatment/",
        "supports": "HbA1c review every 3-6 months; treatment depends on individual context, not this authored history.",
    },
    {
        "id": "sps-thyroid-monitoring",
        "title": "NHS Specialist Pharmacy Service: levothyroxine monitoring",
        "url": "https://www.sps.nhs.uk/monitorings/levothyroxine-monitoring/",
        "supports": "Thyroid laboratory monitoring and stable-treatment review.",
    },
    {
        "id": "nhs-antihistamine-review",
        "title": "NHS: Antihistamines",
        "url": "https://www.nhs.uk/medicines/antihistamines/",
        "supports": "Allergy symptom review, sleepiness and medicine suitability considerations.",
    },
]


def history_rows():
    data = json.loads((ROOT / "data/synthetic/mvp1/v1.2/cases.json").read_text())
    rows = []
    observations = {
        "case-101": [
            ["HbA1c: 7.6%", "Fasting plasma glucose: 142 mg/dL"],
            ["HbA1c: 7.4%", "Fasting plasma glucose: 138 mg/dL"],
            ["HbA1c: 7.2%", "Fasting plasma glucose: 132 mg/dL"],
        ],
        "case-102": [
            ["Seated blood pressure: 142/88 mmHg", "Pulse: 78 beats/min"],
            ["Seated blood pressure: 138/86 mmHg", "Pulse: 76 beats/min"],
            ["Seated blood pressure: 134/82 mmHg", "Pulse: 76 beats/min"],
        ],
        "case-103": [
            ["TSH: 3.6 mIU/L", "Free T4: 1.0 ng/dL"],
            ["TSH: 2.9 mIU/L", "Free T4: 1.1 ng/dL"],
            ["TSH: 2.4 mIU/L", "Free T4: 1.2 ng/dL"],
        ],
        "case-104": [
            [
                "Intermittent sneezing and itchy eyes during pollen exposure",
                "No breathing difficulty reported in this authored visit",
            ],
            ["Symptoms reduced after exposure ended", "No daytime sleepiness reported"],
            [
                "Brief recurrence of clear nasal discharge after outdoor exposure",
                "No wheeze or facial swelling recorded",
            ],
        ],
    }
    for ci, case in enumerate(data["cases"]):
        patient = next(p for p in data["patients"] if p["id"] == case["patient_id"])
        extra = (
            "nhs-diabetes-monitoring"
            if ci == 0
            else (
                "sps-thyroid-monitoring"
                if ci == 2
                else "nhs-antihistamine-review" if ci == 3 else "nhm-hypertension"
            )
        )
        for visit, date in enumerate(["2026-01-20", "2026-04-20", "2026-07-20"]):
            for report in range(2):
                id = "document-" + str(201 + ci * 6 + visit * 2 + report)
                kind = (
                    "visit_note"
                    if report == 0
                    else "medication_reconciliation" if ci == 3 else "monitoring_report"
                )
                title = f"{case['condition']} — {kind.replace('_',' ')} · {date}"
                content = [
                    "SAHYOG CARE | " + kind.replace("_", " ").upper(),
                    f"Patient: {patient['display_name']}",
                    f"Recorded date: {date}",
                    f"Clinician: {case['clinician']}",
                    f"Recorded condition: {case['condition']}",
                    "Source encounter status: finished",
                    *observations[case["id"]][visit],
                    f"Recorded medicine: {case['generic']} {case['strength']} ({case['form']})",
                ]
                if report == 0:
                    content.extend(
                        [
                            case["history"],
                            "Visit focus: review the recorded history and observations. No new diagnosis or medicine is generated.",
                        ]
                    )
                else:
                    content.extend(
                        [
                            f"Medication reconciliation: {case['recorded_schedule']}",
                            f"Recorded duration: {case['recorded_duration']}",
                            *case["review_checks"],
                        ]
                    )
                content.extend(
                    [
                        "Evidence scope: values and events are authored for this patient history; not copied from a real patient.",
                        "Source context: " + ", ".join([*case["source_ids"], extra]),
                        "Clinical review pending. Not a treatment or dispensing instruction.",
                    ]
                )
                text = "\n".join(content)
                rows.append(
                    {
                        "id": id,
                        "patient_id": case["patient_id"],
                        "case_id": case["id"],
                        "title": title,
                        "document_type": kind,
                        "recorded_on": date,
                        "source_ids": list(dict.fromkeys([*case["source_ids"], extra])),
                        "visible_text": text,
                        "sha256": hashlib.sha256(text.encode()).hexdigest(),
                        "size_bytes": len(text.encode()),
                    }
                )
    return rows


def apply_history(projection):
    tables = projection["tables"]
    for record in history_rows():
        meta = {
            "schema_version": "mvp1.v1.3",
            "synthetic": True,
            "review_status": "needs_clinician_review",
            "clinical_approved": False,
            "source_ref": "data/synthetic/mvp1/v1.3/records.json",
        }
        tables["documents"].append(
            {
                **meta,
                **{k: v for k, v in record.items() if k != "visible_text"},
                "page_count": 1,
                "mime": "application/json",
                "intake_status": "ready",
                "authenticity": "not_assessed",
            }
        )
        text = record["visible_text"]
        evidence = []
        start = 0
        for line in text.splitlines():
            evidence.append(
                {
                    "doc_id": record["id"],
                    "page": 1,
                    "start": start,
                    "end": start + len(line),
                    "quote": line,
                }
            )
            start += len(line) + 1
        tables["pages"].append(
            {
                **meta,
                "id": record["id"] + "-page-1",
                "document_id": record["id"],
                "page_number": 1,
                "visible_text": text,
                "evidence_spans": evidence,
            }
        )
    tables["clinical_sources"].extend(
        {**s, "accessed_at": "2026-10-29"} for s in SOURCES
    )
    projection["presentation_version"] = "mvp1.v1.3"
    return projection


if __name__ == "__main__":
    target = ROOT / "data/synthetic/mvp1/v1.3/records.json"
    target.write_text(
        json.dumps(
            {
                "schema_version": "mvp1.v1.3",
                "synthetic": True,
                "clinical_approved": False,
                "sources": SOURCES,
                "records": history_rows(),
            },
            indent=2,
        )
        + "\n"
    )
    print(
        "Wrote 24 authored longitudinal records across exactly four existing conditions."
    )
