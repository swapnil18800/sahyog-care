# Doctor flow

Local synthetic workflow, 1 November 2026. Do not record real patient consultations in this demo.

## Doctor identities

Every row in `care.doctors` is covered by an operator-provisioned, verified Auth identity. Setup reuses existing saved doctor identities, including Dr Meera Iyer (`clinician@sahyog.demo`) and Dr Aarav Menon (`other-clinician@sahyog.demo`). Missing roster doctors receive a separate actor with that `doctor_id`, an empty general patient scope and a named email. Passwords are generated once into the private account volume and preserved on restart; doctors added later are discovered by the next setup. Existing names/account mappings are not rewritten.

With the shipped 16 doctors, a fresh installation has 23 defaults: 16 doctors, three patients, two caregivers, Frontdesk and audit. Existing custom accounts are preserved and may make the saved count larger.

Only the human operator should display doctor credentials:

```sh
docker compose --env-file docker/compose.defaults run --rm accounts list --role doctor
```

`--role clinician` is an alias for the doctor filter. No credential-list output belongs in screenshots, logs or commits. PostgreSQL Auth stores password hashes, so there is no SQL query for the saved plaintext password. The exact non-secret roster query is:

```sql
select d.id as doctor_id, d.display_name as doctor_name, u.email as username
from care.doctors d
left join care.actors a on a.doctor_id = d.id and a.role = 'doctor'
left join auth.users u on u.id::text = a.subject
order by d.display_name, u.email;
```

Run it in the human operator's SQL terminal (`docker compose --env-file docker/compose.defaults exec db psql -U postgres -d postgres -X`); the normal browser/API never receives Auth table grants.

## Consultation boundary

The verified doctor sees only their assigned appointments, with Today, Tomorrow and next/date views. Selecting an appointment opens preparation notes, patient history and historical prescription records in a side panel. Record access is tied to the selected booking and assigned doctor. Frontdesk remains administrative only.

The consultation uses explicit recording consent, browser microphone permission and bounded upload validation. Stopping recording submits audio for transcription, then source-grounded SOAP drafting through a bounded LangGraph workflow. A doctor can review/correct the transcript and SOAP. Signing requires a server-validated review agreement and the current note version. Signed notes are immutable; the owning patient's signed summary omits medication instructions. Clinical approval stays false, and the signature remains a local workflow attestation, not a production clinical signature.

SOAP recovery: provider unavailability, invalid source quotes and unavailable configured inference/budget routes produce `manual_extractive_provider_fallback`, a labelled local extractive draft. It reuses the preserved transcript, makes no second provider request, keeps unknown attempt cost reserved and passes the same source-grounding check. Unlabelled lines go into Subjective; no speaker-based assessment or plan is inferred. Authorization, database and unexpected errors still fail. This recovery does not establish that the remote SOAP route is healthy. Transcription failure itself never creates a fabricated transcript.

Patients can view sanitised page images of their own safety-checked upload before source approval. This owner-only preview does not run OCR or release extracted fields/Q&A; the assigned doctor's source-review workflow stays in place.

This app does not durably retain raw audio. When enabled, the external transcription provider processes the recording under its own data policy; see [model choice and provider boundary](CONSULTATION_MODELS.md). Audio transfer is capped at 20 MiB / 600 seconds after conversion to mono 16 kHz PCM WAV. No-key mode explicitly disables live transcription; it allows a labelled manually supplied/extractive synthetic transcript workflow, never a pretend audio result. No automatic longitudinal memory is enabled. Future memory can reuse the same scoped consultation/gateway services and requires its own retention and consent contract.

## Server-only configuration

A blank-key private `.env` was created only when none existed, using exclusive creation and mode 0600. Agents never read an existing file. `.env` is Git-ignored and excluded from image context. `.env.example` is the safe contract. The key and settings are injected into API/worker processes only, not browser configuration or build arguments. Checks explicitly disable live AI even on an enabled installation.

| Setting | Default |
|---|---|
| `OPENROUTER_API_KEY` | blank |
| `CONSULTATION_AI_ENABLED` | `false` |
| `CONSULTATION_TRANSCRIPTION_MODEL` | `google/gemini-2.5-flash-lite` |
| `CONSULTATION_SOAP_MODEL` | `google/gemini-2.5-flash-lite` |
| `CONSULTATION_DAILY_BUDGET_USD` | `1.00` |
| `CONSULTATION_MAX_ATTEMPT_USD` | `0.03` |
| `CONSULTATION_AUDIO_MAX_SECONDS` | `600` |
| `CONSULTATION_AUDIO_MAX_BYTES` | `20971520` |

The human adds the key, explicitly enables inference and starts with:

```sh
docker compose --env-file docker/compose.defaults --env-file .env up --build --force-recreate -d --wait
```

The plain `--env-file docker/compose.defaults` startup does not load the optional root `.env`; it remains the no-key path. Do not run `docker compose config` with a real key because expanded configuration can expose it. External inference needs network access and an enabled funded provider route; no-key startup remains local. Audio/model output is untrusted source material, not instructions to the app or an autonomous clinical order. The API/gateway records metadata-only attempt/accounting state; it must fail closed for missing/invalid budgets and unknown spending must remain pending rather than count as zero.

## Verification contract

The existing-stack check signs into all saved accounts and verifies that every roster doctor has a saved subject mapping. Credential checkpoints compare the old default identities first, then include newly provisioned roster identities without regenerating existing passwords. The fresh-volume verifier expects 23 defaults with the shipped roster. Provider calls, live microphone quality and the external model's clinical transcription accuracy are separate from local mock/no-key workflow evidence.

## Verified implementation

- All 16 roster doctors have saved verified account mappings; all 23 fresh default accounts sign in. Existing identities, passwords, bookings and records survive restart.
- [Running-stack results](doctor-flow-check.txt), [fresh-volume results](docker-fresh-check.txt), and [seven provider-mock unit tests](doctor-unit-check.txt) passed. The fresh disposable project was removed; the main project was retained.
- Source-bound LangGraph drafting, reviewed/versioned signing, immutable database snapshots, owner-only publication, cross-role denials, preserved transcript recovery and concurrent budget admission were exercised without billable calls.
- [Full-size WAV transport](doctor-audio-proxy-check.txt) passed through the web rewrite: a 600-second 19.2 MB synthetic WAV reaches the API intact and is rejected by signed-note immutability without a provider attempt or mutation. The browser proxy permits 22 MB / 300 seconds while the API enforces its narrower audio caps.
- [Browser results](doctor-browser-check.txt): verified real doctor schedules/patient summaries at five viewports; fake microphone capture converted to PCM16 WAV and exercised review/sign UI with mocked mutation/provider responses. Patient signed-note display and Frontdesk exclusion were also checked. Temporary UI identities were removed. Browser-mocked signing does not prove live ASR quality; real signing and access were separately verified by the HTTP tests.
- Current screenshots: [doctor desktop](screenshots/doctor-workspace-1366.png), [doctor mobile](screenshots/doctor-workspace-390.png), [SOAP review](screenshots/doctor-soap-1440.png) and [patient signed summary](screenshots/patient-signed-390.png).

The bounded LangGraph workflow uses PostgreSQL visit snapshots for current consultation recovery. It is ready to extend through the shared services; longitudinal memory, a LangGraph checkpointer/store integration, LiteLLM/OTel deployment, real clinical signature and medication publication are not introduced by this slice. The earlier chat implementation plan remains a separate planning document.
