# Sahyog Care MVP 1 Must Haves

## Product flow plan — 1 November 2026

Organize the product around **Patient, Doctor, Medical store and Front desk** flows. The apps below are capabilities within those flows. Patient, doctor and front-desk workspaces exist; medical store is a planned addition, not a delivered dispensing workflow. See [the flow contract](docs/PRODUCT_FLOWS.md) for role boundaries and delivery gates. Caregiver consent checks and metadata audits remain supporting access controls.

## App 1  Find my doctor and booking

- Patient scope: select Pune/Hyderabad, choose a doctor and book; view owned upcoming, past and cancelled appointments (including reception bookings); cancel or reschedule before start, keeping the same doctor and preparation links. Mock reminders are in-app previews only. Keep records available from patient navigation. Doctor/front-desk refinements follow this patient slice.

- **Direct booking:** Browse or search the doctor directory, select a doctor and available slot, then confirm the appointment. Chat or AI is not required for this path.
- **Symptom-guided booking:** Describe symptoms, check for red flags, identify a suitable specialty, see three doctors with their next available slots, and book.
- Have a clinician approve symptom-to-specialty mappings and red-flag rules for the four selected health issues: abdominal pain, headache, back pain, and joint pain.
- Run urgent-symptom checks before any AI step and provide a clear emergency or human handoff.
- Support patient selection, booking confirmation, safe retries without duplicate bookings, and front-desk override.
- Add test cases for both booking paths, including urgent symptoms and uncertain routing.

## App 2  My records and record Q&A

- Support patient-owned report upload, processing status, and storage under the correct patient.
- Answer questions only from that patient’s records, citing the source document and page.
- Enforce patient boundaries and time-limited caregiver consent; refuse cross-patient or unsupported questions.
- Hand diagnosis and medication-dose questions to a clinician.
- Support prescription extraction as one document intake path within My Records.

## App 3  Consultation scribe

- Create a structured SOAP note draft from a consultation transcript.
- Extract medicines only when stated by the clinician; show stock status as a flag.
- Allow the doctor to review, edit, sign, or reject the draft.
- Save the final note and send notifications only after sign-off.
- Keep edit history and audit events, and delete consultation audio within 24 hours.

## Shared platform  Applies to all apps

- Enforce identity, role, consent, and patient-data boundaries.
- Record who did what, for what purpose, and when.
- Add model/tool failure handling, trace IDs, token and cost limits, rate limits, human review, and recoverable workflow state.
- Use synthetic data for the demo; do not present the prototype as production-compliant.

## Cross-app feature  Medication Plan

- Compare the patient’s uploaded prescription and confirmed current medicines with the new consultation plan. Highlight changes or unclear instructions for the doctor to review.
- After the doctor resolves and signs the plan, show the patient a clear **Start / Continue / Changed / Stop** list. Never issue an unresolved medication instruction automatically.

The four symptom groups are product scope selections. Their clinical routing and urgent-response rules require approval before use as clinical gold labels.
