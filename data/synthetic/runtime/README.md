# Retained development assets

This folder contains only the four PDF fixtures needed for patient intake and verification: `prescription-101.pdf`, `prescription-102.pdf`, `visit-101.pdf` and `visit-102.pdf`. Their bytes are unchanged from the earlier authored dataset; `manifest.json` seals their hashes. No PDF here is a real patient record or approved treatment instruction.

PostgreSQL holds the live directory, schedules, bookings, records, notes and uploads. `api/seed.json` is the single selected development bootstrap for repeatable fresh installation. It includes three fictional patients, five clinical cases across four conditions/four medicines, 30 active records, 12 clinical sources, transcript/SOAP fixtures and the selected historical IDs/text needed for existing citations and consent checks. It never replaces runtime bookings, uploads or immutable note versions.

All old versioned dataset folders and duplicate research JSON/JSONL files were retired on 1 November 2026. Original `schema_version`, `source_ref` and source-asset names in the seed are historical provenance; they are not paths the app must open. The unused legacy prescription PDF was removed; archived source pages and existing uploads still resolve through the database.

Validate with `.venv/bin/python -m scripts.app.check_seed`, or run the standard Docker check, which includes the same validator. It verifies ownership, record/source links, hashes, PDF text, citations, prescription/SOAP evidence, duplicate IDs and clinical publication gates without reading retired/reserved cases. Update the explicit seed and manifest deliberately when changing authored development data; there is no generator that recreates obsolete packages.
