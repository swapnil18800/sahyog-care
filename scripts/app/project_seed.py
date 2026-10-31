"""Explicit development projection. Never recurse or open reserved cases."""

import hashlib, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "data/synthetic/mvp1/v1.1"


def rows(name):
    return [
        json.loads(s) for s in (SOURCE / (name + ".jsonl")).read_text().splitlines()
    ]


def projection():
    wanted = {
        "patients": {"patient-001", "patient-002"},
        "actors": {
            "patient-actor-001",
            "patient-actor-002",
            "caregiver-001",
            "caregiver-002",
            "front_desk-001",
            "doctor-actor-003",
            "doctor-actor-001",
            "compliance-001",
        },
        "documents": {"document-001", "document-002", "rx-document-001"},
        "pages": {
            "page-001-1",
            "page-001-2",
            "page-002-1",
            "page-002-2",
            "rx-page-001",
        },
        "transcripts": {"transcript-001"},
        "encounters": {"encounter-001"},
        "expected_notes": {"note-001"},
        "current_medicines": {"current-medicine-journey"},
        "journeys": {"journey-complete-v11"},
        "medication_plans": {"medication-plan-journey"},
        "appointments": {"consult-appointment-001"},
    }
    out = {}
    for name in [
        *wanted,
        "doctors",
        "slots",
        "specialties",
        "clinics",
        "consents",
        "stock",
        "symptom_policy",
        "source_register",
    ]:
        data = rows(name)
        if name in wanted:
            data = [r for r in data if r["id"] in wanted[name]]
        if name == "consents":
            data = [r for r in data if r["id"] == "consent-001"]
        out[name] = data
    extraction = next(
        r
        for r in rows("prescription_extraction_cases")
        if r["id"] == "extract-rx-001-clean"
    )
    out["prescription_projections"] = [
        {
            "id": "rx-document-001",
            "document_id": "rx-document-001",
            "source_case_id": extraction["id"],
            "mode": "deterministic_development_fixture_no_OCR",
            "fields": extraction["expected"]["fields"],
        }
    ]
    # Projection retains hashes/IDs, excludes raw source_map and reserved evaluation.
    from scripts.app.curated_dataset import apply
    from scripts.app.clinical_history import apply_history
    from scripts.app.clinician_directory import apply_directory

    return apply_directory(
        apply_history(
            apply(
                {
                    "source_version": "mvp1.v1.1",
                    "source_manifest_sha256": hashlib.sha256(
                        (SOURCE / "manifest.json").read_bytes()
                    ).hexdigest(),
                    "tables": out,
                }
            )
        )
    )


if __name__ == "__main__":
    target = ROOT / "api/seed.json"
    target.write_text(json.dumps(projection(), indent=2) + "\n")
    print("Wrote explicit development projection:", target.relative_to(ROOT))
