# Four-condition history extension — v1.3

Exactly four health conditions: established type 2 diabetes, essential hypertension, primary hypothyroidism and seasonal allergic rhinitis. No additional condition or medicine is introduced.

- 24 new authored records: four existing cases × three historical encounters × two records per encounter.
- Together with the four existing PDF-backed records, 28 active records, 14 per seeded patient.
- Arjun Rao: diabetes/hypertension; Kavya Menon: hypothyroidism/allergic rhinitis.
- Record types: follow-up visit notes, monitoring reports and allergy medication reconciliation. Observations, dates and events are authored; no real patient's record is downloaded.
- Existing four medicine entries and clinician-review/publication gates are unchanged. The records describe historical source entries rather than prescribe new treatment.

The reference set grows from nine to twelve official sources. NHS diabetes follow-up, NHS Specialist Pharmacy Service thyroid monitoring and NHS antihistamine review inform the record structure; sources do not validate the invented measurements or establish an India-specific full treatment plan. See [research](../../../../research/mvp1_v1_2/clinical_examples.md) and the source metadata in `records.json`.

Regenerate/validate without modifying frozen v1/v1.1 files:

```sh
.venv/bin/python -m scripts.app.clinical_history
.venv/bin/python -m scripts.app.project_seed
.venv/bin/python -m scripts.app.check_history
python3 scripts/app/preserve_check.py
```

Docker uses the checked-in seed projection. Setup imports these records into `care.medical_records` and the four cases/medicines into `care.clinical_cases` / `care.pharmacy_catalog`. Source page text, ownership, hashes and exact Q&A offsets are retained. Original IDs and immutable notes remain available for audit.

Live clinician hours/availability are operational DB data, separate from historical clinical data. Booking uses current database time and a rolling seven-day window, not these fixed historical visit dates. See [Postgres commands and table guide](../../../../docs/POSTGRES.md).
