# Sahyog Care MVP 1.1

This is a private, closed synthetic demo package. All patients, prescriptions, consultation scripts and doctor personas are fictional. All clinical routes and medicine decisions remain `needs_clinician_review`. No clinician, human reviewer, real prescription, real signature or clinical validation is claimed.

Read the [final report](../../../../MVP1_V11_REPORT.md), [source register](../../../../research/mvp1_v1_1/source_register.md), [policy matrix](../../../../research/mvp1_v1_1/policy_matrix.md), [challenge review](../../../../research/mvp1_v1_1/challenge_review.md), [Kaggle assessment](../../../../research/mvp1_v1_1/kaggle_assessment.md), `coverage.md` and `validation_report.json`.

There are 259 evaluation cases: 170 development and 89 reserved. The 168-case v1 baseline is inherited with schema/provenance updates, source-linked abstention proposals and existing split limitations retained. New cases add one consistent booking journey, 15 policy-rule contracts, 25 independent AI challenge inputs, 48 prescription extraction images and two cross-patient image-access negatives.

Only load root `*_cases.jsonl` files for development. Do not recursively load this package for prompts or tuning. Reserved cases live under `held_out_evaluation/`; their local hashes/owner-only permissions do not replace a controlled evaluation service. The new raw-language challenge cases were authored by a separate AI agent, withheld from the proposer and imported after policy freeze. No NLP model was run on them. OCR variants stay with their base document, and new OCR patient groups are disjoint within that suite; its two splits still share one layout/generator and are not an independent handwriting benchmark.

`source_register.jsonl` and `symptom_policy.jsonl` carry evidence and proposals, not clinically validated software decisions. `challenge_log.jsonl` records actual separate-agent reviewer identities, UTC times, disagreements and author responses. The original frozen research policy hash remains available in those records and the manifest; package rows add challenge references without changing clinical status. Engineering abstention rules are identified as product constraints instead of pretending they come from clinical guidance. `source_mapping` retains each source's urgency class and scope.

The pre-AI reference scaffold is `scripts/demo_gate_v11.py` at the project root. It accepts **authored structured signals only**, rejects use outside an explicit synthetic fixture run, checks those inputs before any model step, and always disables model calls and specialty/slot output. Definite concern proposals select urgent human handoff; raw, absent, conflicting, unknown or uncertain signals do not establish safety. It has no natural-language classifier, AI call, booking integration or production endpoint. The 7/7 measured contract checks are not clinical recall or an app evaluation.

`assets/prescriptions/` contains eight full-page fictional prescription PDFs and six image forms per base: clean, blur, rotation, shadow, occlusion and JPEG compression. These are digitally typeset, not handwriting. Each of the 384 extraction-field labels has page/pixel-region evidence. Eight obscured strength values are null; their sibling clean images must not be used to fill them in. Only medicine name, strength, timing and duration are label fields. No medicine purpose, dosing advice or authenticity claim is provided. AI visual QA checked eight clean layouts and one representative set of all six transformations, not independent human annotation reliability or OCR accuracy.

`journey-complete-v11` links one exact booking/appointment/encounter chain to owned records, prescription extraction, patient confirmation, scribe draft, simulated doctor review/edit/sign and a doctor-only Medication Plan preview. `note-001-v2` uses `signature_kind: simulated_workflow_fixture`, `clinical_approved: false` and an immutable canonical payload hash. It never becomes a real clinician signature. `medication-plan-journey` keeps `patient_visible: false` and patient instructions/status null even after simulated signing. Unresolved/unsigned cases also remain hidden. See `journey.md` for the readable walkthrough.

Inherited Synthea-derived history projections remain private, with original release/redistribution rights unresolved. Do not expose `source_map.jsonl`, source filenames, raw identity metadata or narrative in patient UI/logs. Kaggle ingestion is zero: none of the three individually screened candidates cleared rights, privacy, release identity and annotation requirements. Any later cleared use is supplemental OCR material only.

Inherited WAVs contain silence for transport/retention fixtures. A deletion deadline is not evidence that a deletion job ran. No application, model, OCR, notification, booking-contention, latency, cost or real audio-deletion result is claimed.

Validate from the project root:

```sh
.venv/bin/python scripts/validate_mvp1_v11.py
```

Dependencies are in `scripts/requirements-mvp1.txt`; Pillow is installed transitively by ReportLab and Poppler's `pdftoppm` renders the prescription images. `scripts/build_mvp1_v11.py` refuses to overwrite an existing version by default. Its `--finalize-working-build` flag is only for completing the unreleased working build; preserve released/reviewed versions and create a new version for later changes. Never run the original v1 generator or validator as part of this build. The v1 preservation baseline is checked directly against its original file hashes.

The manifest hashes packaged assets, schemas, JSONL, evidence and reports. The seal hashes the manifest and reserved cases; circular manifest/seal self-hashes are excluded. On validation failure, the previous seal is not replaced. `demo_now` remains fixed at 28 October 2026, 12:00 IST; review events record actual timestamps separately.
