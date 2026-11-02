# Patient flow audit and completion — 2 November 2026

| Requested behavior | Current implementation |
|---|---|
| Symptom booking with generated controls | Mia: local checks, one optional native Jev request for content policy, urgency, information sufficiency and four-specialty scope; fixed safety questions; city/doctor/live-date/time/review cards; explicit protected confirmation. |
| Emergency route | Recognised immediate concerns show 112 and no booking cards. Review/uncertainty handoffs and content blocks are separate from emergencies. No ambulance dispatch or emergency appointment is created. |
| Reusable profanity/explicit-content boundary | Local profanity/explicit-entertainment/instruction checks plus typed Jev content decisions. Mia batches semantic content classification with its existing decision call; no second Llama Guard call. Clinical anatomy and reproductive-health language are not treated as pornography. Standalone prescription checks reuse the Jev content question. |
| Direct booking | Pune/Hyderabad, known-doctor/specialty selection, live eligible dates/times, bearer-protected confirmation and idempotent retry. Existing cancellation, same-doctor rescheduling and in-app mock reminders remain. |
| Personal dashboard | Owned history/records/conditions, next appointments and frequently booked doctors. New preparation cards follow the upcoming doctor's specialty, with NHS sources and no inferred diagnosis. |
| Prescription intake | Private PDF/PNG/JPEG uploads up to 1 MB, at most 10 pages; byte integrity, ClamAV, structural limits and source-review gates. The four retained hash-approved demo PDFs keep their verified fixture path. |
| Unknown-source verification | Unknown files remain held. The patient must explicitly share with their appointment doctor. Only that assigned doctor may inspect a sanitised preview and approve a fictional, source-checked file. Frontdesk/caregiver/unassigned-doctor access stays denied. |
| Extraction and chat | After all gates: local PDF text extraction or Poppler/Tesseract OCR, source details and factual document-scoped answers with exact page citations. Treatment, dose changes, diagnosis and unsupported explanations hand off. |
| Tamper/unsafe handling | Rejected, unready, scanner-unavailable and unreviewed files cannot expose patient pages/extractions/chat. Every uploaded ready-file read rechecks stored byte integrity; a later mismatch rejects the file and clears extracted pages. |
| Tracking | Request UUID, actual OTel trace, workflow/turn IDs, model-attempt ledger, typed Jev decision labels and metadata-only Jaeger spans. |

The obsolete standalone symptom-entry component was removed; its compatibility URL now uses Mia. The old one-question prescription interface and patient/document defaults were replaced. No clinical history, active intake PDF, source citation or required fixture was removed.

## Boundaries still requiring a product decision

- Malware/integrity checks and manual source review do **not** prove forensic authenticity. A fully rewritten forged document can evade automatic edit detection; unknown provenance must stay a human verification decision. Known integrity failures cannot be overridden by the review UI.
- This remains a fictional local demo. Real-patient use requires clinical approval/evaluation of routing and emergency wording, plus consent/retention/operational review. Jev scores are not validated medical danger probabilities.
- OCR is bounded and intended for readable printed material. Handwriting, poor photographs and unclear source text need clinician review; no invented transcription is supplied.
- Prescription chat answers source facts, not unrestricted medical advice. There are no real SMS/email reminders, emergency dispatch, patient medication-plan release or medical-store fulfilment.

## Evidence

- `docs/prescription-intake-check.txt`: actual ClamAV, text PDF/image/scanned-PDF OCR, source review, citations, assignment denials and post-processing tamper refusal.
- `docs/patient-prescription-browser-check.txt`: patient upload/hold/share → assigned-doctor preview/review → ready source/cited chat at desktop 1366 and mobile 390; temporary test artifacts removed.
- `docs/litellm-ui-check.txt`: private dashboard login, wrong-password denial, model roster and isolated database-role denial for clinical/Auth schemas.
- `docs/mia-combined-unit-check.txt`: combined native decision, policy/emergency precedence, offline headache follow-up and calendar controls without extra inference, plus existing patient/assistant protections.

[Jev setup, dashboard and logs](JEV_AND_TRACKING.md) · [Full verification history](VERIFICATION.md).
