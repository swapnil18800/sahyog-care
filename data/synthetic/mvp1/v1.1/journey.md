# Complete fictional workflow journey

This walkthrough is a workflow fixture, not a real consultation or doctor-reviewed clinical plan. Every medicine decision remains `needs_clinician_review`. The doctor persona's review/signature is simulated.

1. **Booking:** `booking-journey` confirms `consult-appointment-001` for `patient-001`, using the exact doctor, clinic, slot and idempotency key on that appointment. `encounter-001` resolves to the same appointment and patient. Direct booking does not require symptom AI.
2. **My Records:** `document-001` provides a patient-owned historical projection; `record_qa-001` cites its actual page/span. `rx-document-001` is the new full-page fictional outside prescription. Its provenance is authored fictional data; it is never certified authentic.
3. **Visible prescription fields:** `extract-rx-001-clean` transcribes two invented medicine entries with name, strength, timing and duration regions. Its occlusion sibling leaves the covered strength null. Cross-patient extraction cases deny access.
4. **Patient current-use report:** `current-medicine-journey` records a fictional confirmation for `medicine-001`, linked to the exact prior prescription line. This report is separate from an uploaded prescription and a clinician order.
5. **Consultation and scribe:** `transcript-001` has patient/doctor turns and offsets. `note-001` is the unsigned draft; `note-001-v2` contains exact clinician-speaker evidence for fictional tokens and records simulated review/edit/sign events.
6. **Simulated review/signature:** the v2 note is `simulated_signed`, with `signature_kind: simulated_workflow_fixture`, `clinical_approved: false`, a fictional doctor actor and canonical signed payload hash. A later mutation requires a new version/hash; the validator demonstrates that changing the payload invalidates the stored hash. No final clinical persistence or real notification is claimed.
7. **Medication Plan:** `medication-decision-journey` has `simulated_doctor_decision: Continue` from an explicit authored doctor turn, while real `doctor_decision` and clinically signed version remain null. `medication-plan-journey` shows this candidate only in its doctor-only preview. Its patient instructions and display status remain null and `patient_visible` is false. A simulated signature cannot clear clinical review.

`journey-complete-v11` links all these IDs. The old `journey-001` remains as an inherited fixture. Raw text may be read only within the patient-scoped synthetic workspace, not written into audit/trace metadata.
