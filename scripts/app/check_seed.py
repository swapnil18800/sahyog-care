"""Validate the one development bootstrap and its four byte-preserved intake PDFs.

Read only explicitly named seed/assets; never load archive or reserved cases.
"""

import hashlib
import json
from collections import Counter
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "data/synthetic/runtime"


def check():
    seed = json.loads((ROOT / "api/seed.json").read_text())
    tables = seed["tables"]
    assert seed["bootstrap_contract"] == "selected-development-only.v1"
    assert (
        not {
            "journeys",
            "appointments",
            "specialties",
            "stock",
            "symptom_policy",
            "source_register",
            "slots",
        }
        & tables.keys()
    )
    for rows in tables.values():
        assert len({row["id"] for row in rows}) == len(rows)
        assert all(
            row.get("split") not in {"held_out", "held_out_evaluation", "reserved"}
            for row in rows
        )

    patients = {row["id"] for row in tables["patients"]}
    clinics = {row["id"]: row for row in tables["clinics"]}
    doctors_by_city = {}
    for doctor in tables["doctors"]:
        assert doctor["synthetic"]
        assert doctor["clinic_id"] in clinics
        assert doctor["clinic_ids"] == [doctor["clinic_id"]]
        city = clinics[doctor["clinic_id"]]["city"]
        doctors_by_city.setdefault(city, Counter())[doctor["specialty"]] += 1
    expected = dict.fromkeys(
        ["Endocrinology", "Cardiology", "Allergy and immunology", "Internal medicine"],
        2,
    )
    assert doctors_by_city == {"Pune": expected, "Hyderabad": expected}
    sources = {row["id"] for row in tables["clinical_sources"]}
    cases = {row["id"]: row for row in tables["clinical_cases"]}
    medicines = {row["id"] for row in tables["pharmacy_catalog"]}
    assert len(patients) == 3 and len(sources) == 12
    assert len(cases) == 5 and len(medicines) == 4
    assert len({c["condition"] for c in cases.values()}) == 4
    for kind in ["clinical_cases", "pharmacy_catalog"]:
        for row in tables[kind]:
            assert row["synthetic"] and not row["clinical_approved"]
            assert row["review_status"] == "needs_clinician_review"
            assert set(row["source_ids"]) <= sources
    for case in cases.values():
        assert case["patient_id"] in patients and case["medicine_id"] in medicines

    documents = {row["id"]: row for row in tables["documents"]}
    pages = {row["id"]: row for row in tables["pages"]}
    active = [row for row in documents.values() if not row.get("archived")]
    assert len(active) == 30
    assert Counter(row["patient_id"] for row in active) == {
        "patient-001": 14,
        "patient-002": 14,
        "patient-003": 2,
    }
    for page in pages.values():
        assert page["document_id"] in documents
        for evidence in page.get("evidence_spans", []):
            assert (
                page["visible_text"][evidence["start"] : evidence["end"]]
                == evidence["quote"]
            )
    for document in active:
        assert document["patient_id"] in patients
        assert document["synthetic"] and not document["clinical_approved"]
        assert set(document.get("source_ids", [])) <= sources
        linked = [
            page for page in pages.values() if page["document_id"] == document["id"]
        ]
        assert linked and len(linked) == document["page_count"]
        if document.get("case_id"):
            assert document["patient_id"] == cases[document["case_id"]]["patient_id"]
        if document["schema_version"] in {"mvp1.v1.3", "sahyog.patient-demo.v1"}:
            raw = linked[0]["visible_text"].encode()
            assert document["sha256"] == hashlib.sha256(raw).hexdigest()
            assert document["size_bytes"] == len(raw)

    manifest = json.loads((PACKAGE / "manifest.json").read_text())
    assert len(manifest["files"]) == 4
    assert set(manifest["files"]) == {
        str(p.relative_to(PACKAGE)) for p in (PACKAGE / "assets").iterdir()
    }
    for name, digest in manifest["files"].items():
        asset = PACKAGE / name
        raw = asset.read_bytes()
        assert hashlib.sha256(raw).hexdigest() == digest
        document = next(row for row in active if row.get("asset_path") == name)
        assert document["sha256"] == digest and document["size_bytes"] == len(raw)
        pdf = PdfReader(asset)
        linked = sorted(
            (page for page in pages.values() if page["document_id"] == document["id"]),
            key=lambda p: p["page_number"],
        )
        assert len(pdf.pages) == len(linked)
        for rendered, page in zip(pdf.pages, linked):
            assert " ".join(page["visible_text"].split()) in " ".join(
                rendered.extract_text().split()
            )

    for projection in tables["prescription_projections"]:
        assert projection["document_id"] in documents
        if projection.get("schema_version") != "mvp1.v1.2":
            continue
        assert len(projection["fields"]) == 8
        for field in projection["fields"]:
            evidence = field["evidence"]
            text = pages[evidence["page_id"]]["visible_text"]
            assert text[evidence["start"] : evidence["end"]] == evidence["quote"]
            if field["uncertainty"]:
                assert field["value"] is None

    note = next(
        row for row in tables["expected_notes"] if row["id"] == "note-natural-001"
    )
    transcript = next(
        row for row in tables["transcripts"] if row["id"] == "transcript-natural-001"
    )
    turns = {turn["id"]: turn for turn in transcript["turns"]}
    for field in [
        *note["soap"].values(),
        note["medicine_drafts"][0]["name"],
        note["medicine_drafts"][0]["dose"],
    ]:
        evidence = field["evidence"]
        assert (
            turns[evidence["turn_id"]]["text"][evidence["start"] : evidence["end"]]
            == evidence["quote"]
        )
    assert note["patient_plan"] is None and not note["clinical_approved"]
    assert note["medicine_drafts"][0]["timing"] is None
    assert note["medicine_drafts"][0]["duration"] is None
    print(
        "PASS: standalone development seed; 3 patients, 5 cases across 4 conditions/medicines, 30 records, 12 sources and 4 PDFs; IDs, owners, hashes, PDF text, citations, prescription/SOAP evidence and clinical gates"
    )


if __name__ == "__main__":
    check()
