> Local startup now uses the self-contained Docker Compose stack in [LOCAL_DOCKER.md](LOCAL_DOCKER.md). The Supabase CLI path below is a legacy development option; no hosted account/API keys are needed for Docker.

# Architecture and API/data contracts — MVP 1

**Scope:** a local synthetic workflow with public patient registration. Frontend presentation → versioned FastAPI routes → reusable services → PostgreSQL/private object storage. Supabase email/password is the identity provider. No model/OCR call, clinical decision engine, real signature or notification transport exists.

| Boundary | Implementation / owner |
|---|---|
| Web routes | `/`, `/doctors`, `/records`, `/symptoms`, `/clinician`, `/sign-in`, `/audit`; `web/components/domains/` |
| Shared UI | `components/ui.tsx`, one CSS token system, native modal confirmation, one authenticated API client |
| Identity | Supabase SSR browser/server clients, `proxy.ts` verified refresh; FastAPI `auth.py` validates bearer via provider and resolves subject |
| Services | `booking.py`, `access.py`, `records.py`, `scribe.py`, `core.py`; API and future MCP must call these same rules |
| Replaceable adapters | `db.py` transactions; `storage.py` local/private Supabase implementations; fixture-only generation/notification state explicitly labeled |
| Seed boundary | `api/seed.json` is the sole explicit development bootstrap → `seed.py`; `check_seed.py` validates its four retained PDFs, sources and links; no reserved inputs or recursive import |
| Runtime state | Private `care` schema: actors, fixtures, appointments, documents, immutable note_versions, audit, quotas, handoffs |
| Worker | Separate `api.app.worker`; Postgres queue and `FOR UPDATE SKIP LOCKED`; byte allowlist and owned page projection |

**Authorization:** every protected route depends on one provider-verified actor and shared durable 120 requests/minute quota. Browser role/patient IDs are requests, never grants. Patient ownership is checked per operation. Caregiver reads require active purpose/resource-specific consent at demo time. Clinicians require assigned doctor ID and confirmed encounter booking; front desk can book only assigned patients. Compliance can read metadata audit only. Private-schema RLS denies anon/authenticated roles. `care_api` group grants only necessary table operations; API policies allow that group, with actor-level checks in services. An elevated DB connection bypasses RLS and therefore still requires explicit service checks. Operator creates any login/password outside migration; never grant `care_api` to browser roles.

| API v1 contract | State / evidence |
|---|---|
| `GET /directory?q=&specialty=&offset=&limit=` | Guest-safe fictional directory, slots, total; offset bounded, 50 maximum; no medical routing |
| `GET /me`; `POST/GET /bookings` | Stable opaque IDs; booking request has patient, slot, idempotency key, optional front-desk override; `booked` result |
| `GET /patient/overview` | Patient-only earliest future confirmed appointment, joined live clinician/clinic/time and saved preparation; includes reception-created bookings |
| `GET/PUT /bookings/{id}/preparation`; `POST .../documents`; `GET .../documents/{document_id}/pages` | Patient-only edits until the appointment ends; optimistic note versions, five-attachment limit and idempotent links. Owning patient and assigned slot clinician may read; no general clinician access to the patient's record library |
| `GET /patients/{id}/documents`; `GET /documents/{id}/pages` and `.../prescription` | Owned/consented pages only; original or uploaded document ID, 1-based page, exact mapped text |
| `POST /uploads`; direct PUT; `POST /documents/{id}/complete` | Intent binds actor/patient/hash/size/MIME; received → validating → processing → ready/needs_review/rejected; local size cap 1 MB, storage reference for hosted |
| `POST /questions` | Only bounded historical-status fact; citation `{document_id,page,start,end,quote}`; unsupported or clinician_handoff has no answer/citations |
| `GET /encounters/{id}`; `POST .../draft`; `POST .../actions` | Supplied transcript; deterministic fixture draft; draft → edited/rejected/simulated_signed; each transition creates version/hash; optimistic expected_version |
| `GET .../medication-preview` | Doctor-only prescription/current-use/draft sources, unresolved differences; patient_visible always false |
| `GET /patients/{id}/medication-plan` | Owned patient sees only withholding reason and null instructions |
| `POST /symptoms` | Source-linked human handoff, no route/shortlist/model; raw symptom text is not persisted |
| `GET /audit?offset=&limit=` | Compliance only; action/resource/actor/outcome/time/trace metadata; max 100 |

**Invariants:** sorted advisory locks serialize idempotency key and slot claims; unique constraints backstop races across workers. Same actor/patient/slot/key returns one appointment. Key reuse with changed identity/payload returns 409. Fixture slot-021 + patient-001 binds live booking to encounter-001/doctor-003. Other bookings have no invented consultation. Note payloads are append-only with canonical SHA-256 and DB update/delete rejection; edits retain source provenance but are labeled clinician additions. Counterfactual medicine scenarios are fixture demonstrations, not measured NLP. Stock is only a flag. Simulation never marks clinical_approved, final clinical persistence or real notification delivery true.

**Errors/traces:** stable `detail.code`; 401 identity, 403 scope, 409 contention/version/state, 410 expired local upload, 422 unsupported input, 429 quota, 503 dependency. Each response has a server-generated UUID `X-Trace-ID` and no-store cache policy. Failures retain client form state. Audit schema cannot carry raw question/record/transcript content. General API access logging is disabled in documented run command.

`api/openapi.json` is the frozen machine contract; `web/lib/api-schema.d.ts` is generated. `web/lib/contracts.ts` adds domain presentation shapes for routes with flexible fixture payloads. Breaking changes require a new API version. No vector DB is required for the single exact fact capability.

Appointment preparation uses `care.appointment_preparations` and `care.appointment_documents`, private RLS tables. Notes are patient-reported context, separate from `note_versions`, supplied transcripts and medication instructions. The linked clinician workspace displays preparation separately. Frontend `lib/upload.ts` shares the private intake procedure between Overview and My records. Browser drafts stay in memory until explicitly saved; background overview refresh pauses while changes or upload retries are pending. Audit entries contain action/resource metadata, never note text or document pages.

Public email registration always resolves to a new patient actor and private profile after provider verification. `care.ensure_patient_actor(uuid)` serializes first access, returns existing actor mappings unchanged, and has no role/scope inputs. Browser roles have no execution privilege. Public users never inherit fixture patient scopes. Staff provisioning refuses public-email reassignment.

The current presentation layer is `mvp1.v1.2`: two named fictional patients, four researched clinical examples, four pharmacy catalogue entries and four rendered documents. The explicit seed upgrades only versioned fixture payloads and presentation names. It retains legacy clinical source IDs/text and runtime uploads/immutable notes. Active encounter metadata selects a new versioned transcript/note template/prescription/current-use source. Unknown stock and incomplete timing/duration remain unresolved. Database layout and inspection SQL are documented in [POSTGRES.md](POSTGRES.md).

Current operational scheduling supersedes the frozen-clock baseline: `care.clinics`, `doctors`, `doctor_schedules` and `slots` own directory/working hours/timestamps. A narrow definer function materialises seven days of slots; runtime can only read this master data and mark slots booked. The API locks retry key/doctor/slot and rejects past/lead-time, schedule, active-status, manual-block and overlapping-booking conflicts. Slot FK and unique constraints backstop persistence. Existing bookings retain timestamps. The worker refreshes the window every minute; directory requests also refresh it. Browser requests are no-store and refresh every 30 seconds.

`care.clinical_cases`, `pharmacy_catalog` and `medical_records` hold the four-condition clinical projection and 30 records. Source metadata and original frozen evaluation material remain separate for provenance. Directory APIs no longer read old directory fixture payloads. Record access checks precede page/extraction retrieval. See [Postgres reference](POSTGRES.md).

Front desk now has a separate `/front-desk` surface and sign-in landing, with reception-only navigation, assigned-patient lookup, date-filtered administrative appointments (all creators within that scope) and assisted booking through the existing booking service. `services/reception.py` enforces front-desk role and verified patient scope and selects no clinical columns. Role checks remain server-side; hiding patient navigation is presentation only. Booking audit attribution is derived from the verified actor, not its client checkbox. No cancellation/check-in/billing or new clinical workflow is added.

### Jev and metadata tracing — 2 November 2026

The local stack now includes LiteLLM, OTel Collector and Jaeger. API responses retain the request UUID `X-Trace-ID` and add a separate actual OTel trace ID plus opaque workflow/turn UUIDs. Graph/model/worker spans use a metadata allowlist; request events and model-attempt accounting persist in private PostgreSQL tables. Jev uses native typed System One decisions for the synthetic Mia scope. See [configuration, tracking and privacy boundaries](JEV_AND_TRACKING.md).
