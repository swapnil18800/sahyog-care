# Remaining clinical decisions

> Historical research note. Associated JSON/JSONL datasets, evaluation cases and archive preservation baselines were retired on 1 November 2026. Filenames/counts below describe that earlier work, not current runtime inputs. Written source/review evidence remains; clinical approval is still absent.

No clinician is available. Independent AI source/challenge review does not resolve these decisions; every affected rule or medicine item stays `needs_clinician_review`.

1. Confirm India-appropriate concerning signals, urgency thresholds and temporal windows for abdominal pain, headache, back pain and joint pain; define emergency versus urgent destination and exact patient-facing handoff text.
2. Set scope for children, pregnancy/postpartum, hormone treatment, coexisting illness and resolved episodes; approve how uncertainty, negation, mixed symptoms and Hindi-English/other language inputs are handled.
3. Approve any routine care route or specialty and three-doctor shortlist eligibility. No routine clinical route is currently enabled.
4. Review fictional medicine normalization and explicit Start/Continue/Changed/Stop decisions across prior prescription, current-use report and new plan; decide what evidence and missing-field resolution are required for patient wording.
5. Define valid real clinician review/signature and patient-publication gates. A simulated workflow signature is never clinical sign-off; patient instructions remain hidden.

Separate nonclinical blockers: human team review, app/OCR implementation and measured evaluation; source-image and inherited Synthea redistribution rights; real audio deletion/notifications/contention tests; privacy/security review and controlled holdout storage.
