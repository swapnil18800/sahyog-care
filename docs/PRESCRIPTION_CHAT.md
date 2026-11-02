# Prescription conversations

2 November 2026. The user authorized prescription facts plus general medicine uses and side-effect education for patient uploads and doctor-shared prescriptions. This remains a synthetic local demo with clinical approval false.

## Available behaviour

**My records → choose a readable prescription → Ask this prescription** supports named medicines, ordinal references such as “the second medicine”, and follow-ups such as “What are its common side effects?” Prescription facts cite exact source lines/page offsets; separate general education replies link to a curated NHS reference. Split name/strength/timing/duration lines stay within their visible medicine block. Unclear names and ambiguous questions request clarification. No brand, formulation or combination equivalence is inferred.

The same service reads reviewed uploads and patient-owned shared prescription records through the existing records/ownership boundary. This change does not add a doctor prescription-publishing workflow or turn a simulated signed SOAP summary into a released prescription. Draft medication instructions remain withheld. New uploads still need the previously agreed safety checks and assigned-doctor source review before extraction or chat; file previews remain available after safety checks.

General education covers only the four existing generic ingredients. It does not infer why a patient received a medicine, recommend a dose, assess interactions/suitability, diagnose a reported symptom, advise on missed doses or change treatment. Those questions hand off to a doctor/pharmacist. Clinical approval and pharmacist review of this demo's reference summaries are not claimed.

## Reference evidence

These primary NHS pages were checked on 2 November 2026. The bundled summaries contain limited general uses and selected common side effects, not complete product information, dosing, UK contact instructions or individual recommendations. No source page is fetched with a patient's question or document.

| Ingredient | General education source |
|---|---|
| Metformin | [NHS Metformin: uses and common side effects](https://www.nhs.uk/medicines/metformin/) |
| Amlodipine | [NHS Amlodipine: uses, mechanism and common side effects](https://www.nhs.uk/medicines/amlodipine/) |
| Levothyroxine | [NHS Levothyroxine: uses and side effects](https://www.nhs.uk/medicines/levothyroxine/) |
| Cetirizine | [NHS about cetirizine](https://www.nhs.uk/medicines/cetirizine/about-cetirizine/) and [side effects](https://www.nhs.uk/medicines/cetirizine/side-effects-of-cetirizine/) |

`api/app/services/prescription_chat.py` owns the deterministic replies and reference version. There is no new generative model route or paid generation attempt. The later user-authorized [seven-day opt-in memory layer](CHAT_MEMORY.md) adds a private PostgreSQL conversation store shared with the doctor flow. Existing optional Jev content moderation remains accounted and fail-closed. Its prescription prompt now distinguishes legitimate medicine education from clinical suitability; confidence thresholds and unsafe-content criteria are unchanged. Only source-verified generic names accompany the bounded patient questions; raw source pages are not sent for question moderation.

`POST /api/v1/questions` accepts up to three previous user questions (400 characters each), the current question (500 characters) and one supported medicine topic hint. History document IDs must match the selected document. Only current authorized source evidence can identify a medicine; client history or topic hints cannot add evidence, grant access or expose another prescription. Assistant text is never accepted as evidence. Each request rechecks ownership, document readiness and uploaded-byte integrity before moderation. Conversation is transient by default; an explicitly opted-in seven-day saved context can restore locally from the current source, using a version and idempotent turn ID. Switching documents never reuses the previous document's conversation. Clear also forgets the saved context when enabled. Audit/trace records remain metadata-only.

## Verification

- Passed: 95 focused Docker tests across `test_prescription_chat.py`, `test_document_intake.py`, `test_consultations.py` and `test_guardrails.py`, covering named/ordinal/pronoun follow-ups, bounded history and topic hints, all four references, source offsets and split fields, ambiguity/uncertainty, treatment/symptom handoffs, malicious history, cross-document rejection and access-before-moderation.
- A live browser journey used disposable synthetic patient/doctor identities, a new private authored PDF, actual assigned-doctor source review and the configured live Jev moderation service. It verified general education, a contextual side-effect follow-up, distinct prescription/NHS links, Clear and switching to an existing patient-owned shared prescription without retaining the prior conversation. Temporary identities/upload/link/bytes were removed.
- Screenshots were inspected at 390×844, 768×1024, 1280×800, 1366×768 and 1440×900. Citation links wrap within their controls; no horizontal document overflow was detected. Temporary screenshots: `/private/tmp/sahyog-ui-check/prescription-conversation-*.png`.
- Passed: frontend type checks, the web production build during container startup, Docker API/web builds and the running application update. The complete fresh-install suite was not rerun in this slice; its earlier separate reschedule replay assertion failure is recorded in [the prior verification report](SOAP_AND_UPLOAD_FIXES.md).

All changes remain uncommitted. Existing accounts, bookings, private uploads and previous SOAP/upload fixes are retained.
