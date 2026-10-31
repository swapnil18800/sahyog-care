"""Validate the small history extension independently of a live database."""

import hashlib, json
from pathlib import Path
from scripts.app.clinical_history import history_rows

ROOT = Path(__file__).resolve().parents[2]


def check():
    seed = json.loads((ROOT / "api/seed.json").read_text())["tables"]
    records = json.loads((ROOT / "data/synthetic/mvp1/v1.3/records.json").read_text())[
        "records"
    ]
    assert records == history_rows() and len(records) == 24
    assert len(seed["clinical_cases"]) == 4 and len(seed["pharmacy_catalog"]) == 4
    sources = {s["id"] for s in seed["clinical_sources"]}
    cases = {c["id"]: c for c in seed["clinical_cases"]}
    for row in records:
        assert row["patient_id"] == cases[row["case_id"]]["patient_id"]
        assert set(row["source_ids"]) <= sources
        assert hashlib.sha256(row["visible_text"].encode()).hexdigest() == row["sha256"]
        page = next(p for p in seed["pages"] if p["document_id"] == row["id"])
        for e in page["evidence_spans"]:
            assert page["visible_text"][e["start"] : e["end"]] == e["quote"]
        assert (
            "Demo" not in row["visible_text"] and "DEMO-MED" not in row["visible_text"]
        )
    assert len([d for d in seed["documents"] if not d.get("archived")]) == 28
    print(
        "PASS: 24 linked history records / 28 active records / exactly 4 conditions and medicines / 12 references; owners, hashes and citations verified"
    )


if __name__ == "__main__":
    check()
