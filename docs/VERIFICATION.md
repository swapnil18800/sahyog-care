# Implementation verification — 29 October 2026

Closed synthetic workflow evidence only. Structural dataset validation, application checks, model/OCR metrics, clinical review and production readiness remain distinct.

## Docker-first local setup update

The Docker recipe supersedes the earlier multi-terminal/Supabase-CLI startup path below. The original app evidence is retained as historical evidence, not relabeled as a Docker run.

| Outcome | Result | Evidence |
|---|---|---|
| Clean install with empty, isolated Docker volumes | **PASSED** | `python3 docker/verify_fresh.py`; all servers healthy; eight accounts automatically created; full real-auth/API journey passed; disposable project removed. [Redacted results](docker-fresh-check.txt) |
| Single-command startup | **PASSED** | `docker compose --env-file docker/compose.defaults up --build -d --wait`; PostgreSQL, Auth, gateway, API, worker and production Next.js server, with successful bootstrap/setup dependencies |
| Default accounts and permissions | **PASSED** | Eight default identities: patient, foreign patient, active/expired caregiver, assigned/unassigned clinician, front desk and metadata auditor. Login, ownership, consent, assignment and role checks passed |
| Custom account creation | **PASSED** | Documented `accounts create --role patient --email setup-check@sahyog.demo`; generated credentials saved; custom account signed in, giving nine saved accounts on this machine |
| Restart persistence | **PASSED** | Volume-preserving `down`/`up`; original keys, default passwords/subjects, booking, uploaded page mapping and immutable signed-note hash unchanged. [Redacted results](docker-check.txt) |
| Complete running Docker journey | **PASSED** | `run --rm check`: idempotent/stale booking, exact citations, dose refusal, real private-volume upload/running worker, SOAP source evidence/edit/sign/reject, doctor assignment and patient medication withholding |
| Browser-facing auth/proxy wiring | **PASSED** | Local Auth CORS preflight, server-side auth cookie validation over the internal gateway, public-key-as-user denial, protected request through Next.js proxy |
| No external keys/manual configuration | **PASSED** | Bootstrap generates per-machine local credentials; no hosted provider account or model/OCR key required. Only public client configuration enters web build; private values stay in Docker volumes |
| Existing dataset preservation | **PASSED** | Read-only manifest checks: v1 103 entries, v1.1 174 entries; no dataset regeneration |

Credentials were not printed during verification or committed. The human-only `accounts list` command intentionally displays passwords privately in the operator's terminal. The README lists all default emails/flows and the custom-account command. Local setup specifics and the provider-only versus machine-local storage change are documented in [LOCAL_DOCKER.md](LOCAL_DOCKER.md).

The initial worker permission failure was corrected using PostgreSQL 16 role membership with explicit `INHERIT TRUE`; the final fresh-install and running-worker tests pass under the ordinary runtime role. Account-tool command arguments were corrected and verified through actual custom account creation. TypeScript checks and the production web build pass with Docker-generated public config. No hosted, clinical, OCR or speech-recognition gate is promoted by these local results.

## Public patient signup update

Patient registration supersedes the original disabled-public-signup policy at the user's request. Local-only hosting and synthetic/clinical boundaries remain unchanged.

| Outcome | Result | Evidence and limits |
|---|---|---|
| Real public signup | **PASSED** | Public gateway signup returns a local session; concurrent first `/me` requests create exactly one patient profile. Duplicate signup refuses an existing email and leaves its original login working |
| Private patient scope | **PASSED** | Two independent public accounts get different UUID patient IDs and empty records. Demo documents, other patient records, audit, clinician encounters, demo-patient booking and front-desk overrides are denied |
| Role spoofing / operator collision | **PASSED** | Signup metadata and later metadata updates cannot grant roles or patient scope; spoofed app metadata cannot set the trusted operator marker; operator provisioning refuses a public email; browser DB roles cannot execute registration SQL |
| Public patient booking | **PASSED** | New UUID profile books an available slot; same-key retry returns the same appointment; another patient cannot reuse the key; claimed-slot retry with a new key returns 409 |
| Fresh Docker install | **PASSED** | Updated [fresh-install report](docker-fresh-check.txt) includes public signup and existing eight-account demo journeys |
| Restart persistence | **PASSED** | After rebuilding/restarting services without removing volumes, the real public Auth identity, private profile and booking remain; the original nine operator accounts still sign in with unchanged credentials |
| Browser UI | **PASSED** | Chrome signup inspected at actual 390×844, 768×1024, 1366×768, 1440×900 and 1920×1080 viewports; no horizontal overflow. Guest slot selection survives signup/sign-in navigation and page reload. [Screenshot](screenshots/signup-1440.png). Account submission/booking correctness verified through live Auth/API checks |
| Developer checks | **PASSED** | TypeScript check, production Next.js build, Python compilation, OpenAPI regeneration; immutable v1 103 / v1.1 174 manifest hashes preserved |

The legacy Supabase-CLI acceptance source was updated to expect patient signup but that full legacy suite was not rerun for this change. Current runtime evidence comes from Docker's live checks. Public test credentials were generated in checker memory, never printed or stored in the operator account file. Email delivery/ownership verification and password recovery are absent locally; no hosted exposure or clinical readiness is claimed.

## Natural names and curated clinical records — v1.2

The active application projection now uses Arjun Rao, Kavya Menon and eight named fictional clinicians, with General medicine directory labels. Repeated demo labels are removed from active screens; a clear synthetic-training / no-clinical-use footer remains. Login identifiers and permissions are preserved.

| Outcome | Result | Evidence and limits |
|---|---|---|
| Four focused clinical examples | **PASSED structurally** | Type 2 diabetes/metformin, hypertension/amlodipine, hypothyroidism/levothyroxine and allergic rhinitis/cetirizine. Four cases, four pharmacy entries and nine references verified directly with read-only SQL against the running database. [Research and clinical limits](../research/mvp1_v1_2/clinical_examples.md) |
| Rendered records and provenance | **PASSED** | Two visit summaries (two pages each) and two prescription records (one page each). All six PDF pages visually inspected; file sizes/hashes, extracted page text, prescription fields, exact SOAP spans, source links and missing-duration uncertainty validated by `python -m scripts.app.check_curated_dataset` |
| Upgrade and real API journey | **PASSED** | Existing nine account logins/default credentials, old uploads, original booking/signed hash and public signup profile/booking checkpoint preserved. Natural names and active prescription fields pass live Docker journey checks; foreign-patient/new caregiver access denied |
| Fresh-machine setup | **PASSED** | Updated [Docker fresh-install report](docker-fresh-check.txt) includes the four-case load plus booking, upload/worker, SOAP/signature gates and public signup checks |
| Postgres inspection | **PASSED** | Documented container `psql` command and SELECTs executed; nine `care` tables listed; four case rows and 4/4/9 dataset counts returned. No Auth credentials printed |
| Frontend / preserved evaluation assets | **PASSED** | TypeScript and production build pass; OpenAPI/client regenerated. Frozen v1 103 and v1.1 174 manifest hashes unchanged |
| Browser directory | **PASSED** | Chrome checked at 390×844, 768×1024, 1366×768, 1440×900 and 1920×1080. Natural clinician names/English language labels render without horizontal overflow; [current screenshot](screenshots/natural-directory.png). Authenticated record content checked through real API and rendered PDFs |

Clinical correctness/sign-off remains **unapproved**. Sources support associations and review considerations; authored histories, observations and regimens are synthetic examples, not patient treatment recommendations or proof of clinical validation. Pharmacy stock is unknown; no substitutions, dispensing, medicine publication or symptom routing are enabled. Existing caregiver consent for archived document-001 is retained without extension to new records. The full legacy Supabase-CLI suite was not rerun; current acceptance evidence is the real Docker/Auth/API suite.

## Live scheduling and four-condition record expansion — v1.3

This supersedes the frozen clock/directory fixture behavior in the original implementation sections. Active clinician names and clinic details now come from operational tables, not fixture lookups. No `Demo Clinician`, `Demo consultation service` or `Fictional persona` labels remain in the active directory UI/API. Both localhost and 127.0.0.1 are supported browser origins; pages/API requests use no-store behavior.

| Outcome | Result | Evidence and limits |
|---|---|---|
| Real time and operational directory | **PASSED** | API timestamp matches wall time; future slots only with 15-minute lead; relational clinician-name edits appear immediately; active/schedule changes remove availability and restoration re-enables it. [Current live check](live-scheduling-check.txt) |
| Booking correctness | **PASSED** | Expired/blocked/changed-hours slots rejected; two concurrent attempts yield one booking and one conflict; overlapping-time booking denied; booked slots disappear; original key retry works even for historical bookings |
| Setup preserves operator edits | **PASSED** | Changed a schedule start, reran the operational seed inside a rolled-back transaction; edited start retained and no original default hours reinserted. Existing booking timestamps, credentials, uploaded pages and original immutable signed hash remain unchanged |
| Four conditions / records | **PASSED structurally** | SQL: four cases, four pharmacy entries, 28 medical records (24 added history records), 12 sources. Linked owner/source/hash/exact spans validated independently by `scripts.app.check_history`; new-history factual Q&A citation resolves. No clinical approval asserted |
| Read-only inspection guide | **PASSED** | `docs/sql/inspect.sql` executed successfully with ON_ERROR_STOP; 16 tables listed; clock, clinicians, clinic hours, slots, appointments, cases, pharmacy entries, records and metadata inspected without Auth credentials |
| Fresh installation | **PASSED** | Updated [fresh Docker report](docker-fresh-check.txt): real Auth, seeded hours, dynamic bookings, running upload worker, records/citations, clinician state gates and public signup all pass on empty volumes |
| Browser interaction | **PASSED** | Live names and current date options observed; selecting another date loads that day's available slots; a generated slot selected for Dr Priya Nair survives signup navigation and full reload. [Current screenshot](screenshots/live-booking-1440.png); actual 390×844, 768×1024, 1366×768, 1440×900 and 1920×1080 viewports checked without horizontal overflow |
| Developer / data checks | **PASSED** | TypeScript, production Next.js build, Python compilation, generated OpenAPI client, 24-record history validator and four-PDF validator; frozen v1 103/v1.1 174 hashes unchanged |

Research links and authored-data boundaries are recorded in `data/synthetic/mvp1/v1.3/README.md` and `research/mvp1_v1_2/clinical_examples.md`. No real patient data is imported; treatment/dispensing/signature and symptom-routing gates are not promoted. Existing identities and original clinical evidence are retained. Legacy Supabase-CLI checks remain historical; current evidence is from Docker's live suite.

## Original implementation checks

| Outcome | Result | Command / evidence and limits |
|---|---|---|
| Running API + real Supabase auth | **PASSED** | `scripts/app/local.py acceptance`; disposable provider email/password accounts, real HTTP server and temporary Postgres DB; 7 grouped tests passed in 3.83 s |
| Missing/invalid/expired tokens | **PASSED** | `test_01_auth_boundary`; provider validation returns 401 for all three; public signup was disabled in the original baseline (superseded by the patient signup checks above); guest directory 200; verified patient `/me` 200 |
| Direct booking, retry, changed-patient key reuse | **PASSED** | `test_02_booking_retry_scope_contention`; stable appointment ID on same key; changed patient/key payload conflict denied |
| Simultaneous/stale slot claim | **PASSED** | Two HTTP threads: exactly one 200, one 409. Two Chrome tabs independently reproduced stale selection refusal; `booking-stale-slot.jpg` |
| Front-desk attribution and assigned scope | **PASSED** | Dedicated front-desk account books assigned patient; patient cannot assert override. Fixture scope is patient-001; no unrestricted desk access |
| Owner read, foreign denial, caregiver expiry | **PASSED** | `test_03_records_owner_foreign_expiry_citation`; owner 200, foreign patient 403, separate expired-grant actor 403. Every retrieval begins with service authorization |
| Bounded answer and resolving exact citation | **PASSED** | Question against document-001; exact answer matches source page slice at characters 75–108; browser also opened the owned page and returned cited answer |
| Unsupported/diagnosis/dose refusal | **PASSED** | HTTP negative questions have no medical answer/citations; browser dose question shows clinician handoff |
| Supported PDF upload → durable worker → ready | **PASSED** | `test_04_upload_worker`; intent, bearer-protected local PUT, integrity check, complete, independent worker service, ready, owned pages and eight source-linked visible prescription fields with no purpose/instructions. Foreign PUT/extraction denied and arbitrary hash rejected |
| Automated browser file upload | **NOT RUN (BLOCKED)** | Chooser opened; extension rejected setFiles because “Allow access to file URLs” is disabled. No permission setting was changed. Manual native file selection remains available |
| Signed private-storage adapter locally | **PASSED** | `test_07_private_signed_storage_adapter`: real local Supabase private bucket, signed direct PUT, authenticated read, public read denied; disposable bucket removed |
| Hosted signed direct upload | **NOT RUN** | Adapter/runbook provided, but Vercel/private hosted bucket/worker not provisioned; no hosted-upload proof claimed |
| SOAP source spans and clinician-only medicines | **PASSED** | `test_05_scribe_state_evidence_immutability`; each SOAP quote resolves to source turn slice and medicines to clinician speaker; patient/ambiguous fixture scenarios emit no medicines |
| Clinician edit/version/sign/reject | **PASSED** | Real HTTP and Chrome edit/save/simulate-sign; immutable canonical hash; stale version 409; post-sign edit denied; DB update trigger refuses mutation; reject scenario checked ([browser safety state](screenshots/scribe-safe-failure.jpg)) |
| Unsigned notification and patient Medication Plan gate | **PASSED** | Draft notification withheld; simulation changes only to simulated/no-delivery state; comparison stays doctor-only with null patient instructions even after simulation |
| Wrong clinician / patient scribe access | **PASSED** | Patient and unassigned clinician both 403; correct clinician requires actual linked booking |
| Symptom handoff and redacted audit/RLS | **PASSED** | `test_06_symptoms_audit_rls`; no model, route or shortlist; audit schema metadata only; anon DB role cannot read private documents |
| Durable rate-limit boundary | **IMPLEMENTED; threshold NOT RUN** | Verified actor dependency applies shared Postgres 120/minute quota to every protected route. No separate saturation/latency claim |
| TypeScript check / Next.js production build | **PASSED** | `npm --prefix web run check`; `npm --prefix web run build`; Next.js 16.4.3 App Router and SSR proxy compile |
| Immutable dataset preservation | **PASSED** | `python3 scripts/app/preserve_check.py`: v1 103 and v1.1 174 manifest file hashes match. Original reports/seals were not rewritten |
| Original structural dataset evidence | **PRE-EXISTING PASS; not rerun** | v1.1 validation_report.json reports structural checks and 7 structured-signal gate checks. Not an application/clinical metric |
| Repository/secret handling | **PASSED** | Root AGENTS/.gitignore/.env.example present; ignore checks for env/private keys/build/uploads; 66 implementation/evidence text files scanned without opening excluded secrets; zero credential-pattern matches. Git index empty; no staging/commit |
| Clinical approval / real signature / real notification | **NOT RUN** | No qualified clinical reviewer, signature or notification integration |
| OCR / handwriting / speech recognition | **NOT RUN** | No engine/model path. WAV fixture is silent. Fixture notes/page text are deterministic, not measured model output |
| Audio deletion | **NOT RUN** | No audio intake/deletion job; immutable source audio assets preserved |
| Vercel preview/UI→API authorized call | **NOT RUN (BLOCKED)** | Read-only CLI availability check found no usable account session. No preview, hosted provider/region/bucket/worker verified |
| Production readiness/compliance | **NOT ASSESSED** | Private synthetic demo only; no enterprise/compliance or clinical safety claim |

Machine evidence: [JUnit results](acceptance.xml); tests in `api/tests/test_journey.py`. Tests run against an actual HTTP API and Supabase provider, not an in-process auth bypass. Test accounts use random passwords only in memory and are deleted after the run. Application logs do not carry raw health text, bearer headers or passwords. The source projection itself is synthetic application data, not log content.

## Visual and interaction evidence

Behance gallery/module and Dribbble references were inspected in the user's Chrome browser. Web retrieval could not fetch Behance; browser screenshots were used instead. Observed inspiration: clear appointment/date cards and restrained natural colors. No reference assets, clinician photos or unobserved design claims were copied. The ui-ux-pro-max healthcare search informed calm tokens; marketing/testimonial suggestions and low-contrast soft controls were not applied to this functional demo.

All three core screens were captured and visually inspected at actual measured viewport dimensions below. A fresh browser tab also verified final Overview → My Records link navigation and the [visible prescription fields](screenshots/prescription-fields-mobile.jpg). An older automation tab stopped delivering clicks; refreshing browser control resolved the check without changing navigation rules. Before saving, `innerWidth/innerHeight` were checked; `documentElement.scrollWidth` equaled the viewport width in every recorded case. An earlier override targeted a different tab; those mislabeled booking captures were replaced. Full-page captures may place fixed navigation at its original scroll offset; viewport dimensions are the browser layout dimensions, not the full document image height.

| Viewport | Booking cards/selection | Owned pages/citation/Q&A | Clinician transcript/editor/comparison |
|---|---|---|---|
| 390×844 | [PASSED](screenshots/patient-booking-390.jpg) | [PASSED](screenshots/records-390.jpg) | [PASSED](screenshots/clinician-390.jpg) |
| 768×1024 | [PASSED](screenshots/patient-booking-768.jpg) | [PASSED](screenshots/records-768.jpg) | [PASSED](screenshots/clinician-768.jpg) |
| 1280×800 | [PASSED](screenshots/patient-booking-1280.jpg) | [PASSED](screenshots/records-1280.jpg) | [PASSED](screenshots/clinician-1280.jpg) |
| 1366×768 | [PASSED](screenshots/patient-booking-1366.jpg) | [PASSED](screenshots/records-1366.jpg) | [PASSED](screenshots/clinician-1366.jpg) |
| 1440×900 | [PASSED](screenshots/patient-booking-1440.jpg) | [PASSED](screenshots/records-1440.jpg) | [PASSED](screenshots/clinician-1440.jpg) |

Checked: visible navigation, single-column mobile composition, appointment cards and slot buttons, native patient selector, Q&A form, owned page text wrapping, clinician fields/evidence links, actions/hash wrapping and comparison cards. No horizontal scrolling/clipping observed at these sizes. Core buttons/slot inputs/citations use minimum 44px controls; focus outlines and native modal focus behavior exist. No complete screen-reader audit or WCAG certification is claimed. Real-device browser testing remains separate from Chrome viewport emulation.

Known limitations: one linked transcript/encounter; one exact factual Q&A capability; known synthetic PDF bytes only; visible prescription fields are copied from selected development labels, never measured OCR; no PDF authenticity or antivirus claim; medicine safety counterexamples are authored fixture scenarios; simulated review only; no patient medication instructions; no validated symptom NLP/specialty/shortlist; local caregiver consent uses frozen demo time; no general-language/OCR/STT/provider metrics; hosted account/region/storage/worker gates open. Next smallest slice: verify private Vercel + hosted Supabase + independent worker with one direct upload and authorized cited answer.

## Dedicated reception workspace — 29 October 2026

Front-desk sign-in lands at `/front-desk`, with reception-only navigation, a daily appointment board, assigned-patient search and assisted booking with an explicit review. Front-desk visits to patient pages redirect to reception. The protected workspace API returns administrative fields only and keeps the existing server-held patient scope; the default receptionist is assigned Arjun Rao. Clinical records, medication plans, clinician notes and audit access remain denied.

**PASSED:** the full running-stack suite and an isolated fresh-volume installation, including other-role rejection, foreign-patient denial, visibility of both patient and reception bookings, same-key retry, claimed-slot rejection and verified-role audit attribution. Evidence: [running-stack results](reception-check.txt), [fresh-install results](docker-fresh-check.txt). README and Postgres inspection instructions cover the new workflow.

Authenticated Chrome checks created an assisted appointment for Arjun Rao with Dr Meera Iyer, retried without duplication and verified persistence after navigation/reload. Direct `/records` navigation returned to reception. Assigned-patient search excluded Kavya. Visually inspected actual viewport sizes: [390×844](screenshots/reception-390.png), [768×1024](screenshots/reception-768.png), [1366×768](screenshots/reception-1366.png), [1440×900](screenshots/reception-1440.png) and [1920×1080](screenshots/reception-1920.png), with no horizontal overflow. Mobile [appointment cards](screenshots/reception-mobile-roster.png) and [booking controls](screenshots/reception-mobile-booking.png) were also inspected. This is browser viewport emulation, not real-device or full screen-reader certification.

TypeScript and the production build pass. The immutable v1/v1.1 manifest checks remain unchanged. No new clinical workflows or broader receptionist permissions were introduced.

## Localhost signup CORS correction

The Auth gateway now returns the exact matching allowed origin for `http://localhost:3000` and `http://127.0.0.1:3000`, with Vary: Origin. Other origins receive no CORS grant. Forced localhost redirects are removed; either supported app hostname can be used directly. Local Auth redirect allowlists include both hosts.

**PASSED:** real signup and password login from each Origin; signup OPTIONS preflight with the SDK header set; exactly one matching Access-Control-Allow-Origin on the signup response; untrusted-origin preflight lacks a CORS grant. Full scheduling/records/clinical gate/signup checks also pass after a volume-preserving force recreation. [Current results](cors-check.txt). Chrome opens the signup page at localhost without redirect. README now covers start/update commands, accounts, signup, live time, four-condition scope, Postgres inspection and restart/data preservation.


## Clinician specialty alignment — 29 October 2026

**PASSED:** `docker compose --env-file docker/compose.defaults run --rm check` on the updated running stack. Added checks cover two clinicians in each of four specialties, filtering by actual specialty name and identifier, unknown-specialty empty results, searches for all four active conditions, upgrade of old generic defaults, and preservation of operator-edited specialty/focus values. The complete existing booking, reception, records, signup and clinical-gate checks also passed.

**PASSED:** TypeScript, Next.js production build, `git diff --check`, and immutable manifest preservation (v1: 103; v1.1: 174 files). No clinical records, historic citations or appointments were rewritten.

Chrome verified Endocrinology filtering returns Aarav Menon and Ananya Sen, and allergic-rhinitis search returns Nisha Shah, Kabir Sethi and Priya Nair. Screenshots inspected at [390×844](screenshots/specialties-390.png), [768×1024](screenshots/specialties-768.png), [1280×800](screenshots/specialties-1280.png), [1366×768](screenshots/specialties-1366.png) and [1440×900](screenshots/specialties-1440.png); no horizontal overflow. The [mobile card](screenshots/specialties-mobile-card.png) shows readable specialty/focus text and slots. Browser viewport emulation only.

Scope, source references and profile assignments: [Clinician directory](CLINICIAN_DIRECTORY.md). README and PostgreSQL inspection queries are updated. Direct booking remains independent of the unapproved symptom-routing feature.

## Patient next appointment and preparation — 29 October 2026

**PASSED:** the [running-stack suite](appointment-preparation-check.txt) and [fresh empty-volume Docker installation](docker-fresh-check.txt). The new checks cover earliest future appointment ordering, reception-created bookings, a private new patient's empty overview and first booking, durable notes, concurrent revision conflict, expired appointment write denial, idempotent prescription links, exact assigned-clinician page access, foreign-patient attachment denial, staff/caregiver/unassigned-clinician denials and browser-role/RLS restrictions. Existing booking, records, scribe, signup and reception checks remain passing.

**PASSED:** TypeScript and Next.js production build; v1 (103 files) and v1.1 (174 files) immutable manifest checks. A save failure found during initial verification was corrected by serializing preparation writes with an advisory lock; the runtime role still cannot update booked appointment rows.

Authenticated Chrome saved an authored patient note and confirmed its exact text after reload. The next appointment's clinician, specialty, clinic, date and time came from the running API. Inspected [390×844](screenshots/patient-overview-390.png), [768×1024](screenshots/patient-overview-768.png), [1280×800](screenshots/patient-overview-1280.png), [1366×768](screenshots/patient-overview-1366.png) and [1440×900](screenshots/patient-overview-1440.png), with no horizontal overflow. Also inspected [mobile preparation controls](screenshots/patient-overview-mobile-preparation.png) and the [complete overview](screenshots/patient-overview-complete.png). This is Chrome viewport emulation, not real-device or full screen-reader certification.

**Browser file selection blocked:** the native chooser opened from the overview, but the extension's disabled “Allow access to file URLs” setting rejected automated file selection. No browser permission was changed. Real HTTP upload, independent worker processing, appointment attachment/retry and patient/assigned-clinician page retrieval passed; a completed browser upload is not claimed. The supplied patient-owned synthetic PDF restriction remains in force.

README, architecture and PostgreSQL guides include the preparation flow, ownership and metadata-only inspection queries. No clinical approval, new patient medication instructions or notification delivery is introduced. Changes remain unstaged and uncommitted.
## Patient flow and archive retirement — 1 November 2026

Patient navigation now covers Overview, Book a doctor, My appointments and My records. Booking offers Pune/Hyderabad. The patient history API includes reception-created bookings under verified patient ownership and separates upcoming, past and cancelled lists with pagination. Before start, cancellation retains history and releases the slot; same-doctor rescheduling claims the new slot and releases the old one atomically. Version checks and stored change results handle stale requests, concurrency and retries. Preparation remains attached to the stable appointment ID. Original booking retries still resolve after rescheduling. Reminder cards are in-app mock previews with a nominal 24-hour reminder time; there is no scheduled email/SMS delivery.

**PASSED:** [final running-stack report](patient-flow-check.txt) and [fresh empty-volume installation after archive removal](docker-fresh-check.txt). New checks cover both cities, patient-owned reception history, foreign/staff denials, past/upcoming/cancelled pagination, failed reschedule retaining the original slot, concurrent change contention, slot reuse after cancel/reschedule, replayed change requests, original booking replay after rescheduling, and preparation retention. Existing booking, records, scribe, signup, reception and immutable-note persistence checks pass.

**PASSED:** TypeScript, production Next.js build, touched frontend formatting, retained-data checks and `git diff --check`. The standalone seed validates without archive reads; all five retained PDF hashes and all 28 active record links/citations remain valid. Generated OpenAPI and TypeScript contracts include the new lifecycle schemas.

With explicit user approval, the v1/v1.1 archives and five obsolete archive tools were removed after dependency migration and fresh-install verification. Migration 006 removes unused fixture copies while operational/clinical tables remain intact. See [retention](DATA_RETENTION.md).

**NOT RUN:** browser interactions, screenshots and responsive visual checks for this new UI. Two browser inventory attempts returned “The browser access host is unavailable.” Earlier screenshots are historical evidence. Doctor/front-desk refinement and medical-store implementation remain later work.
## Final dataset consolidation — 1 November 2026

**PASSED:** [existing-stack checks](dataset-cleanup-check.txt) and [fresh-install checks](docker-fresh-check.txt) after removing the remaining versioned datasets and old research JSON/JSONL. Both reports include `check_seed.py` plus the full HTTP journey suite. Existing-stack checks confirm saved accounts, bookings, uploads, source page mappings and immutable note hashes survived. No live database data or upload volume was deleted.

The only data inputs left are the explicit `api/seed.json` bootstrap and four unchanged PDF fixtures in `data/synthetic/runtime/assets`, with their hash manifest. v1.2 case fields and v1.3 history text were compared with the seed before removing their redundant copies. The unused legacy PDF, six obsolete research data/baseline files and seven old authoring/projection/validation helpers were removed; written research notes remain as historical source evidence. Test/upload paths and Docker packaging use the consolidated asset folder. The legacy upload test now selects the current `rx-document-101` fixture, consistent with its downstream scribe checks.

`check_seed.py` checks unique IDs, selected-development scope, two patient owners, four cases/medicines, 28 records, 12 references, all four PDF hashes/text, citation spans, prescription/SOAP evidence and clinical gates. Current setup/demo/retention links and `git diff --check` pass. No UI behavior or visual validation claim was added by this consolidation. See [retention](DATA_RETENTION.md).
## Balanced city directories — 1 November 2026

Added eight fictional profiles to the standalone bootstrap: four for Pune and four for Hyderabad. Each city now has eight doctors, with two each in endocrinology, cardiology, allergy and immunology, and internal medicine. All bootstrap doctors have explicit clinic IDs; setup no longer assigns cities by array position. New profiles receive the existing Monday–Saturday schedules and rolling booking slots. Setup retains existing operator edits, accounts, appointments and clinical source links; it does not provision staff logins for the new directory profiles.

**PASSED:** [running-stack report](city-directory-check.txt), [fresh-install report](docker-fresh-check.txt), standalone seed validation and `git diff --check`. API checks assert eight active doctors per city, two per specialty, available future slots and combined city/specialty filtering. Existing scheduling checks verify setup idempotency, operator-edit preservation and booking contention; the full records, consent, signup, scribe, preparation and reception checks remain passing. No clinical routing, patient records or medication instructions were added.
## Patient navigation and booking cleanup — 1 November 2026

Replaced the sidebar and empty workspace header with a single responsive top navigation: Home, Book a doctor, Appointments and Records. Removed the decorative hero, sidebar promotional card/footer, repeated branding and “Patient area / Local workspace” labels. Home starts with functional Pune/Hyderabad choices, followed by appointment/record shortcuts; signed-in appointment preparation stays below those booking choices. The header gains rounded corners, an inset position and a subtle shadow on scroll, following the supplied High Insights reference while keeping Sahyog's palette.

The booking page puts location, specialty, date and search controls together above the directory. Doctor cards show four initial times and an expandable list for the remaining slots. Selecting a time opens the appointment summary; on small screens it appears above the directory and receives focus. The selected slot/key survives reload and signup/sign-in. Server authorization, idempotency, booking rules and clinical gates were unchanged.

**PASSED:** TypeScript, Next.js production build, Docker frontend rebuild/health, touched-file formatting and `git diff --check`. User-approved local Playwright with headless Chrome was used because the in-app browser was unavailable. Captured and inspected the supplied reference at rest/after scrolling and the updated app at 390×844, 768×1024, 1280×800, 1366×768 and 1440×900. No horizontal overflow at those sizes. City choices and the first booking slots are visible without scrolling at every tested size. Scroll rounding, mobile menu opening, keyboard focus/Tab order, Escape return focus and selection CTA visibility passed. These are browser viewport checks, not a claim of real-device or full screen-reader certification.

| Viewport | Home city choices bottom | First booking slot bottom | Horizontal overflow |
|---|---:|---:|---|
| 390×844 | 404 px | 669 px | None |
| 768×1024 | 394 px | 708 px | None |
| 1280×800 | 406 px | 634 px | None |
| 1366×768 | 406 px | 636 px | None |
| 1440×900 | 406 px | 636 px | None |

**PASSED:** real mobile browser journey with reduced motion: Hyderabad → specialty/search filtering → expanded time selection → reload with the same selection/key → synthetic patient signup → restored authenticated selection → confirmation → same-key retry without a duplicate → appointment navigation → mock reminder → cancellation → records → sign out. Its synthetic booking was cancelled; no passwords, tokens or browser session state were written to artifacts. Playwright tooling/runners stayed in a temporary directory and were not added to application dependencies. The final menu-focus/disclosure refinement was followed by another responsive/keyboard run and a healthy production frontend rebuild.

Selected evidence: [Home](screenshots/care-home-1366.png), [desktop booking](screenshots/care-booking-1366.png), [mobile booking](screenshots/care-booking-390.png), [rounded navigation on scroll](screenshots/care-nav-scrolled-1366.png). Earlier screenshots remain historical evidence.

## Personalised role Home — 1 November 2026

Patient, Doctor and Frontdesk now have separate Home dashboards, verified identity labels, styled available-date booking controls, a 112 link and a proper footer. Three patient profiles have owned records and seeded past/future visits; bootstrap totals are now 3 patients, 5 cases across 4 conditions, 30 records and 9 local accounts. Full current-stack/fresh-stack checks and five-viewport Playwright checks passed. See [scope, sources and screenshot evidence](PERSONALISED_HOME.md). Earlier counts above are historical evidence.

## Doctor consultation flow — 1 November 2026

All 16 roster doctors now have saved verified logins; all 23 fresh defaults sign in. The new doctor workspace provides date/period-filtered appointments and an assigned-patient summary. Consent-gated audio, bounded WAV transport, LangGraph source-grounded SOAP, versioned review/signing, transcript recovery and patient-only signed summaries are implemented. Frontdesk remains excluded, and clinical approval/medication publication stay withheld. The app canvas is white.

[Doctor flow, configuration and evidence](DOCTOR_FLOW.md) covers the passing main/fresh Docker checks, seven provider-mock unit tests, 600-second WAV proxy test and five-viewport browser checks. Live ASR quality remains unverified until an operator supplies the key and runs an authorized synthetic provider evaluation. All changes remain uncommitted.

## Personalised doctor brief and Mia — 1 November 2026

Doctor Home now has a date-scoped day brief, specialty reading and deterministic read-only scoped chat. Once-only seeding added 28 visits to the running installation and covers all 16 active doctors. Surgery data is explicitly untracked. Patient/guest Mia has typed direct-booking cards, explicit protected confirmation, guest resume and fail-closed 112/human handoff for health concerns; routine symptom routing remains disabled.

[Scope, source links and evidence](ASSISTANTS.md) records 56 passing unit tests, full main/fresh Docker checks, five-viewport browser checks and successful confirmation retry behavior. No external inference or new patient/clinical corpus was introduced. Changes remain uncommitted.

## Mia symptom navigation — 2 November 2026

The user-authorized synthetic navigator now asks explicit urgent-concern/adult/complex-context questions before showing source-linked doctor candidates for supported descriptions. Clinical approval stays false. See [scope and current evidence](ASSISTANTS.md#symptom-navigation-verification--2-november-2026): 86 unit/regression tests, full running-stack check, mobile/desktop symptom-flow browser checks, frontend typecheck/production build and formatting checks passed. The additional older sign-in/retry browser rerun was declined; its prior evidence remains dated 1 November.

## TypeSafe Jev, LiteLLM and trace tracking — 2 November 2026

- [121 focused tests](jev-unit-check.txt) passed: native Jev Choice/Noul shape and abstention, fixed/dynamic symptom workflow, budgets/unknown costs, tracing privacy/exporter failure and existing assistant/consultation behavior.
- [Native decision/accounting integration](jev-flow-check.txt) passed using real local PostgreSQL and a mocked provider. Questions, scope, urgent overrides, invalid output and per-attempt cost/correlation were verified; mock-charge rows were removed. No paid inference occurred.
- [Full running-stack acceptance](jev-stack-check.txt) and [fresh-volume acceptance](docker-fresh-check.txt) passed, preserving the main installation's accounts/data. The disposable project alone was removed.
- [Actual trace verification](jev-tracking-check.txt) passed: API request records reach Jaeger; a locally rejected LiteLLM request joins the caller's trace without upstream inference. Prompt/key sentinels and span events are absent. Proxy source event capture is disabled and the collector explicitly drops events/unknown attributes.
- [Composer browser check](jev-browser-check.txt) and [guest correlation browser check](jev-tracking-browser-check.txt) passed. Mobile/desktop composer screenshots were inspected; Enter/Shift+Enter, unique turn IDs, sign-in resume and original idempotency intent were verified. Booking writes in the correlation browser test were mocked. Temporary UI identity was removed.
- TypeScript, production build, touched-file Black/Prettier and diff checks passed. Clinical approval remains false; live provider quality, availability and billing were not evaluated.

[Configuration, SQL and trace viewer](JEV_AND_TRACKING.md) · [Mobile composer](screenshots/mia-composer-390.png) · [Desktop composer](screenshots/mia-composer-1366.png). Changes remain uncommitted.

## Patient flow completion and combined Jev — 2 November 2026

- [198 focused tests](mia-combined-unit-check.txt), [combined native decision integration](mia-combined-flow-check.txt), [running-stack acceptance](patient-completion-stack-check.txt) and [fresh-volume acceptance](docker-fresh-check.txt) passed without paid inference. Combined decisions include content policy, urgency, sufficiency and directory scope in one request; deterministic emergency overrides remain first.
- [Prescription intake checks](prescription-intake-check.txt) passed with ClamAV, bounded PDF/image parsing, printed/scanned OCR, mandatory source review, exact-source citations, access denials and post-extraction byte-tamper rejection. Malware scanning cannot prove authenticity; unknown-source files stay held until the assigned doctor reviews an explicitly shared upload. No diagnosis or medication directions are generated.
- [Desktop/mobile browser journey](patient-prescription-browser-check.txt) passed for specialty preparation, upload hold, owner sharing, assigned-doctor review and patient source-linked factual questions. Temporary test identities/files were removed. TypeScript, production build and formatting checks passed. See [patient scope and remaining limits](PATIENT_FLOW_AUDIT.md).
- [LiteLLM dashboard login and database isolation](litellm-ui-check.txt) passed after the live restart; no inference is performed by this check.
- The user authorized Docker to load private settings and one billable fictional Jev call. [Live metadata](jev-live-check.json) confirms `typesafe/jev-1.14` was called once, with zero separate moderation calls. It returned `insufficient` / `unsupported` / `appropriate`, producing a handoff without an emergency card. Actual recorded cost was $0.000059220; the correlated Jaeger trace was found with 13 spans. This does not demonstrate successful symptom-to-doctor routing for that example. No paid retries were made.

Private settings were never read or displayed. Main inference is now enabled; the default acceptance runner refuses live flags before model calls. Use the isolated fresh-stack runner for further no-key regression checks. Clinical approval remains false. All changes remain uncommitted.

Inspected browser evidence: [mobile upload hold](screenshots/patient-upload-held-390.png), [doctor source review](screenshots/doctor-source-review-1366.png), [mobile source-linked question](screenshots/patient-prescription-chat-390.png). These captures precede the final shorter question placeholder and source-link label polish.

## Mia clarification recovery — 2 November 2026

[142 focused tests](mia-clarification-check.txt) passed in Docker with mocked inference, covering the exact sneezing/itchy-nose description, mandatory safety questions, no second model call for fixed controls, uncertainty clarification, preserved model labels/reason codes, explicit unsupported/concerning handoff and emergency precedence. No clinical thresholds were lowered. Native question wording now treats a clear nasal symptom pair as enough to consider follow-up questions without requiring a diagnosed/seasonal allergy. A missing-information or confidence abstention asks for a fuller description instead of the generic handoff; it still exposes no doctor options or navigation token. The validated labels remain visible alongside the failing policy reason in the response and metadata-only validation trace.

The API image was rebuilt and API/worker restarted using Docker-loaded private settings. No private settings were read and no paid call was made. Live Jev classification after this wording change remains unverified; the earlier live result is preserved as historical evidence. No frontend/schema change was needed. Diff checks passed; changes remain uncommitted.

## App-wide request tracking — 2 November 2026

[158 focused tests](request-tracking-unit-check.txt) passed, covering JSON tracking metadata validation/removal, payload/header mismatch, strict domain validation, JSON body bounds, retained route metadata, existing telemetry privacy and Mia safety. TypeScript checks and production Docker startup passed; API, worker and web became healthy with the private settings loaded by Docker. No private settings were read or printed.

The initially added request-tracking panel and its browser store were removed following the user’s correction. JSON payload correlation and independent server IDs remain. [Browser checks](request-tracking-browser-check.txt) verify the payload/header linkage without exposing a tracking panel.

[LiteLLM UI checks](litellm-ui-check.txt) reconfirmed operator login, wrong-password denial, configured models and clinical/Auth database isolation. No provider inference was performed. [Tracking semantics and dashboard instructions](JEV_AND_TRACKING.md#api-tracking-payload) distinguish client correlation from the authoritative server ID and distributed trace. Changes remain uncommitted.
