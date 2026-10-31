"""Validate new clinical-case links, immutable source spans and rendered PDF text."""

import hashlib, json
from pathlib import Path
from pypdf import PdfReader
from scripts.app.curated_dataset import PACKAGE, records, spec

ROOT = Path(__file__).resolve().parents[2]


def check():
    data = spec()
    projection = json.loads((ROOT / "api/seed.json").read_text())
    tables = projection["tables"]
    assert len(data["cases"]) == 4 and len(data["patients"]) == 2
    assert len({c["medicine_id"] for c in data["cases"]}) == 4
    sources = {s["id"] for s in data["sources"]}
    for case in data["cases"]:
        assert set(case["source_ids"]) <= sources
        assert case["patient_id"] in {p["id"] for p in data["patients"]}
    for kind in ["clinical_cases", "pharmacy_catalog"]:
        assert len(tables[kind]) == 4
        assert all(
            r["synthetic"]
            and not r["clinical_approved"]
            and r["review_status"] == "needs_clinician_review"
            for r in tables[kind]
        )
    for document in records(data):
        asset = PACKAGE / document["asset_path"]
        pdf = PdfReader(asset)
        assert len(pdf.pages) == len(document["pages"])
        seeded = next(r for r in tables["documents"] if r["id"] == document["id"])
        assert seeded["sha256"] == hashlib.sha256(asset.read_bytes()).hexdigest()
        assert seeded["size_bytes"] == asset.stat().st_size
        for page, text in zip(pdf.pages, document["pages"]):
            extracted = " ".join(page.extract_text().split())
            assert " ".join(text.split()) in extracted
            assert not any(
                token in text
                for token in ["DEMO-MED", "test-unit", "Demo Patient", "mock-U"]
            )
    for page in tables["pages"]:
        if page.get("schema_version") != "mvp1.v1.2":
            continue
        for e in page["evidence_spans"]:
            assert page["visible_text"][e["start"] : e["end"]] == e["quote"]
    for projection in tables["prescription_projections"]:
        if projection.get("schema_version") != "mvp1.v1.2":
            continue
        assert len(projection["fields"]) == 8
        for field in projection["fields"]:
            e = field["evidence"]
            page = next(p for p in tables["pages"] if p["id"] == e["page_id"])
            assert page["visible_text"][e["start"] : e["end"]] == e["quote"]
            if field["uncertainty"]:
                assert field["value"] is None
    note = next(n for n in tables["expected_notes"] if n["id"] == "note-natural-001")
    transcript = next(
        t for t in tables["transcripts"] if t["id"] == "transcript-natural-001"
    )
    turns = {t["id"]: t for t in transcript["turns"]}
    for field in [
        *note["soap"].values(),
        note["medicine_drafts"][0]["name"],
        note["medicine_drafts"][0]["dose"],
    ]:
        e = field["evidence"]
        assert turns[e["turn_id"]]["text"][e["start"] : e["end"]] == e["quote"]
    assert note["medicine_drafts"][0]["timing"] is None and note["patient_plan"] is None
    manifest = json.loads((PACKAGE / "manifest.json").read_text())
    for path, digest in manifest["files"].items():
        assert hashlib.sha256((PACKAGE / path).read_bytes()).hexdigest() == digest
    print(
        "PASS: 4 cases / 2 patients / 4 medicines / 4 PDFs; source links, PDF text, ownership, hashes, exact spans and unresolved fields"
    )


if __name__ == "__main__":
    check()
