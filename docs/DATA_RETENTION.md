# Dataset and asset retention

Updated 1 November 2026. The user authorized removal of redundant datasets after their application dependencies were migrated.

The remaining data layout is deliberately small:

- **PostgreSQL:** authoritative mutable directory, schedules, bookings, records, notes, consent and uploads metadata.
- **`api/seed.json`:** one selected development bootstrap for fresh installs. It retains the three fictional patients, five cases across four conditions/four medicines, 30 active records, 12 clinical sources and selected historical IDs/pages/transcripts needed for citations and access checks. It is not a database export or a reserved evaluation suite.
- **`data/synthetic/runtime`:** four active intake PDFs and their hash manifest. [Usage and validation](../data/synthetic/runtime/README.md).
- **`research/*.md`:** written source/review evidence; no clinical approval is implied.

## Removed

The first pass retired v1/v1.1, their five generator/evaluation scripts, 15 unreferenced screenshots and 38 disposable previews.

The second pass removed the v1.2/v1.3 directories after confirming their case fields and history text are preserved in the seed. Their four active PDFs were copied byte-for-byte into runtime/assets. The unreferenced legacy `prescription-001.pdf` was removed; its archived pages, hashes and original source identity remain in the seed/database for citations and existing uploads.

Unused research JSON/JSONL files were removed without opening reserved cases: proposed policy, challenge cases/log, Kaggle assessment, source register and the retired v1 preservation baseline. Written research notes are explicitly marked historical.

Seven obsolete authoring/projection/validation helpers and their unused dataset-generation requirements file were replaced by `scripts/app/check_seed.py`. The validator checks the seed directly rather than maintaining another data copy. Docker and upload tests use only the new asset location. Original record versions/source filenames remain historical provenance and do not require the retired paths to exist.

No live database records, private upload bytes, accounts, credentials or immutable notes were deleted. The earlier migration 006 removed only unused fixture copies, preserving named operational/clinical tables and historical booking links. No additional database migration was needed for the second pass.

## Verify

Run `.venv/bin/python -m scripts.app.check_seed` or the normal Docker check. Validation covers unique IDs, patient ownership, four-condition/four-medicine scope, 30 active records, source references, four asset hashes, PDF text, exact page spans, prescription/SOAP evidence and withheld clinical publication. The Docker check runs it before the live API journey checks. Current results are recorded in [verification](VERIFICATION.md).
