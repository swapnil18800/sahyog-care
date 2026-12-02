# Sahyog Care

Built together by [Bharath Parsam](https://github.com/bharathparsam) and [Swapnil Padhi](https://github.com/swapnil18800). Copied from [bharathparsam/sahyog_care](https://github.com/bharathparsam/sahyog_care) with its full commit history. All patient, clinician and medical data in this repository is synthetic.

Local MVP for appointment booking, private medical records and clinician consultation review. It covers **type 2 diabetes, hypertension, hypothyroidism and allergic rhinitis** with natural fictional names, four medicine entries and 30 seeded records. Clinical sign-off and patient medication instructions remain withheld.

The product plan has four flows: **Patient, Doctor, Medical store and Front desk**. Patient, doctor and front-desk workspaces exist; the medical-store workspace is planned. Its existing four-entry catalogue is fixture data, not a completed store flow. See [flow scope and delivery gates](docs/PRODUCT_FLOWS.md) and [dataset/asset retention](docs/DATA_RETENTION.md).

The directory has **eight fictional clinicians in Pune and eight in Hyderabad**. Each city has two each in endocrinology, cardiology, allergy and immunology, and General Medicine (stored internally as `Internal medicine`). Filter by specialty or search a condition. Each profile shows its care focus. These are fictional profiles. [Specialty scope and sources](docs/CLINICIAN_DIRECTORY.md).

**MCP + LangGraph prototype:** [`mcp/`](mcp/README.md) is a separate Python project that exposes booking, records, clinical and knowledge tools as MCP servers behind a LangGraph supervisor, with CLI, HTTP API and Claude Desktop/Code clients and a free-vs-paid model comparison. It runs on its own small synthetic SQLite dataset and does not yet call this app's services.

## Start the application

Install and start **Docker Desktop with Compose v2**, then run from this directory:

```sh
docker compose --env-file docker/compose.defaults up --build -d --wait
```

Open **http://localhost:3000**. **http://127.0.0.1:3000** also works. Keep one address during a test session; browser sign-in sessions belong to that hostname.

The first run automatically prepares all supported role flows. No separate migration, seed, account-creation or appointment-ingestion command is required. No host Python/Node, Supabase CLI, external API keys or manual environment configuration is required for the default local demo.

### What Docker prepares automatically

The `bootstrap` service generates private local credentials. After PostgreSQL and Auth are healthy, `setup` applies migrations and loads the selected development data from `api/seed.json`. The API and worker wait for successful setup; the web server waits for a healthy API.

| Area | Data available after a fresh startup |
|---|---|
| Doctors | 16 profiles, eight per city; a verified login for every doctor; clinic schedules, rolling seven-day slots and sample appointments for every active doctor |
| Patients | Arjun Rao, Kavya Menon and Riya Sharma, each with a login, owned fictional records and conditions, three historical visits and one initial future visit; doctor roster appointments add further visits |
| Frontdesk | `frontdesk@sahyog.demo`, assigned to Arjun Rao; administrative schedule, patient lookup and assisted booking using the shared live appointments |
| Supporting accounts | Active/expired caregiver and audit accounts, for a total of 23 default logins including doctors and patients |
| Records | 30 seeded records across four existing conditions, source/page citations, four trusted prescription PDF assets and the supplied consultation fixture |
| Infrastructure | PostgreSQL, Auth, gateway, API, worker, web, ClamAV, local OCR tools, LiteLLM, OpenTelemetry Collector and Jaeger |

Patient and doctor sample visits are seeded **once**, using database time and eligible clinic slots. Restarts preserve passwords, bookings, cancellations, reschedules, uploads and operator edits; they do not reset the demo or continually create new sample visits. Initial future visits become past visits as time passes. Live bookable slots continue to use the rolling availability window. Frontdesk shares existing appointment data and cannot read clinical records. The medical-store role is planned and is not provisioned as a working flow.

### Startup with your OpenRouter configuration

To retain enabled Jev/consultation settings, load your private `.env` explicitly:

```sh
docker compose --env-file docker/compose.defaults --env-file .env up --build --force-recreate -d --wait
```

Both startup commands prepare the same role data. The default command disables live inference; the private-file command uses the flags and key you supply. Use `.env.example` as the settings reference. Never share the private file or credential-command output.

To apply code/configuration changes to an existing installation:

```sh
docker compose --env-file docker/compose.defaults up --build --force-recreate -d --wait
```

This preserves accounts, passwords, bookings and uploaded files. The Auth gateway allows both local browser origins above for signup and sign-in. Use this update command if an older running container reports the localhost/127.0.0.1 CORS mismatch.

### Confirm startup completed

```sh
docker compose --env-file docker/compose.defaults ps -a
docker compose --env-file docker/compose.defaults logs --tail=30 setup
```

`bootstrap` and `setup` are one-shot jobs: an exit code of **0** is expected. Setup prints default-account and doctor totals without passwords. Long-running services should be running; allow time for the first ClamAV signature download. If setup fails, fix the reported error and rerun the appropriate startup command above. Do not delete volumes to apply an update.

## Test accounts

Display this machine's saved passwords in your private terminal:

```sh
docker compose --env-file docker/compose.defaults run --rm accounts list
```

| Email | Persona / flow |
|---|---|
| `patient@sahyog.demo` | Arjun Rao: diabetes/hypertension records, booking, upload and cited Q&A |
| `other-patient@sahyog.demo` | Kavya Menon: hypothyroidism/allergy records; cross-patient access denied |
| `riya@sahyog.demo` | Riya Sharma: hypertension records, private dashboard and booking history |
| `caregiver@sahyog.demo` | Time-limited consent for archived document-001 only |
| `expired-caregiver@sahyog.demo` | Expired consent; records denied |
| `clinician@sahyog.demo` | Dr Meera Iyer: assigned consultation, SOAP review and medicine comparison |
| `other-clinician@sahyog.demo` | Unassigned clinician; encounter access denied |
| `frontdesk@sahyog.demo` | Reception desk: assigned-patient lookup, daily schedule and assisted booking for Arjun Rao |
| `audit@sahyog.demo` | Metadata-only audit at `/audit` |

Passwords are generated once per machine and retained in private Docker volumes. The seeded caregiver grant lasts 30 days and is not renewed on restart. Keep password-list output private.

For only the core role logins:

```sh
docker compose --env-file docker/compose.defaults run --rm accounts list --role patient
docker compose --env-file docker/compose.defaults run --rm accounts list --role doctor
docker compose --env-file docker/compose.defaults run --rm accounts list --role front-desk
```

Sign in through the app's **Sign in** button. Patient Home shows owned visits/records; Doctor Home shows the assigned schedule and day brief; Frontdesk opens `/front-desk`. The table above lists representative doctor logins; the doctor-filtered command lists all 16.

## Doctor accounts and consultation flow

Setup provisions a login for **every doctor in PostgreSQL** (16 doctors in the current directory). Existing `clinician@sahyog.demo` (Dr Meera Iyer) and `other-clinician@sahyog.demo` (Dr Aarav Menon) are preserved. Remaining doctors receive named emails such as `nisha.shah@sahyog.demo`; the complete fresh-install default set now has 23 accounts. Restarting preserves generated passwords, identity mappings and operator changes.

To see **doctor usernames and saved passwords**, run this operator command privately:

```sh
docker compose --env-file docker/compose.defaults run --rm accounts list --role doctor
```

Passwords are deliberately not stored as plaintext in PostgreSQL. For a **non-secret SQL roster** of doctors and their login usernames, run the following in the operator SQL terminal:

```sql
select d.id as doctor_id, d.display_name as doctor_name, u.email as username
from care.doctors d
left join care.actors a on a.doctor_id = d.id and a.role = 'doctor'
left join auth.users u on u.id::text = a.subject
order by d.display_name, u.email;
```

Doctor Home offers Today, Tomorrow and upcoming/date filters. Select an assigned appointment to see the patient's preparation, history and prescription records, then start a consultation. Recording requires consent and microphone permission. Stop recording to transcribe and draft SOAP, review/edit the note, then tick the mandatory review agreement before signing. Only the owning patient can read the signed patient summary; Frontdesk cannot access consultation content. Medication instructions remain withheld in the synthetic signed summary.

### Enable optional OpenRouter transcription and SOAP

In your private root `.env`, add `OPENROUTER_API_KEY` in your own editor and set `CONSULTATION_AI_ENABLED=true`. `.env.example` documents the required server-only settings. The default models are configurable `google/gemini-2.5-flash-lite` routes, with a $1/day and $0.03/attempt admission ceiling. Provider usage/cost is tracked separately from clinical content. Model quality and live provider availability require an operator-funded test; no-key tests make no paid calls.

Load the optional private file explicitly:

```sh
docker compose --env-file docker/compose.defaults --env-file .env up --build --force-recreate -d --wait
```

The normal startup command continues to work with live inference disabled. No-key mode supports a clearly labelled manual/extractive draft for synthetic workflow testing; recording never returns a fabricated transcript. The OpenRouter key is passed only to LiteLLM; API/worker use a generated internal proxy credential. Neither enters browser assets or image build arguments. Recording is limited to 10 minutes and a 20 MiB mono 16 kHz PCM WAV upload; this app does not retain raw audio after processing. The configured external provider has its own data policy; use fictional conversations only. See [doctor flow and configuration](docs/DOCTOR_FLOW.md).

## Create an account

**Your own patient profile:** choose **Create account**, enter a test email and matching password of at least eight characters. Local signup signs you in immediately without email delivery and creates a separate, empty patient profile. You can choose a doctor/time before signup and return to confirm it. Public passwords are hashed by Auth and never included in the operator password list.

**An operator-managed test account:**

```sh
docker compose --env-file docker/compose.defaults run --rm accounts create --role patient --email your-name@sahyog.local
docker compose --env-file docker/compose.defaults run --rm accounts list
```

Roles: `patient`, `caregiver`, `clinician`, `front-desk`, `audit`. These accounts use the selected role's existing training scope; their generated passwords are saved automatically. Public signup cannot select staff roles. A publicly registered email cannot be reassigned by the operator tool.

## Try the workflow

Choose **Pune** or **Hyderabad** in **Book a doctor**, then choose a clinician and time. **My appointments** shows upcoming, past and cancelled bookings, including appointments reception booked for you. Before an appointment starts, you can cancel or reschedule to another available time with the same doctor. Rescheduling retains your preparation notes and attachments; cancellation keeps the booking in history. Mock reminder cards offer an in-app preview only: no email, SMS or background delivery is configured.

1. Sign in as Arjun. Choose **Dr Meera Iyer**, a date and an available time; confirm. Retrying returns the same appointment.
2. Open **My records**. Upload `data/synthetic/runtime/assets/prescription-101.pdf`. After processing, ask **“What status is recorded for the historical encounter?”** against `document-101` and open its citation.
3. Sign in as Dr Meera. Review the supplied consultation, create/edit a SOAP draft, simulate sign-off and compare prescription/current-use/draft medicines.

Patient uploads are saved privately in the local Docker `uploads` volume, shared by API and worker at `/private/uploads`; no external file-storage account or paid storage service is needed. Files survive container restarts and rebuilds. After integrity, structure and malware checks, the owner can choose **View uploaded file** to see sanitised page images before doctor approval. Extracted details and prescription chat still require source review by the explicitly assigned doctor. File checks do not prove authenticity. Do not delete Docker volumes to update the app.

**Prescription conversations:** choose a readable prescription in **My records**, whether a reviewed patient upload or a shared prescription record, then use **Ask this prescription**. Follow up with questions such as “Tell me about Metformin”, “What are its common side effects?” or “What strength is written for it?” Prescription facts cite the selected document; general education cites NHS references. The current demo covers Metformin, Amlodipine, Levothyroxine and Cetirizine, with no brand guessing or personal treatment advice. Unsaved context stays in the current tab. See [scope and reference evidence](docs/PRESCRIPTION_CHAT.md). Simulated signed summaries remain separate from prescription publication.

**Optional chat memory:** open **Chat memory** in the doctor day assistant or a patient's prescription chat, then choose **Enable 7-day memory**. This starts a private saved conversation with up to twelve exchanges, a dated topic timeline and an editable text-size preference. Memory survives reload/restart, expires seven days after opt-in and supports forgetting one exchange or the whole chat. Doctor replies refresh from current assigned services; prescription memory remains scoped to one source and clears if that source changes. Saved questions never become medical records or treatment instructions. [Memory layers, privacy and verification](docs/CHAT_MEMORY.md).

If the SOAP provider is unavailable or returns an unverifiable draft, the saved transcript produces a clearly labelled **local extractive draft** without a second paid request. Unlabelled conversation remains in Subjective; absent sections say “Not discussed.” The doctor must review and complete it before signing.

Booking uses **current database time**, a rolling seven-day window and a 15-minute lead time. Default hours are Monday–Saturday, 09:00–12:00 and 14:00–17:00 IST, with 30-minute slots. Hours are editable Postgres rows. The browser refreshes availability every 30 seconds; the server rechecks it at confirmation. The first Arjun/Dr Meera booking links the supplied consultation; existing bookings retain their times.

## Personalised Home

After signing in, **Home** shows a separate workspace for each role. Patients see their name, upcoming and past bookings, frequently booked doctors, owned records and recorded health conditions. Doctors see their assigned schedule and patient preparation. Frontdesk sees administrative appointments and assigned-patient counts. The header shows the verified account name and **Patient**, **Doctor** or **Frontdesk** role. Staff clinical permissions remain enforced by the API.

The three fictional patients each have three historical bookings and one future booking on first setup. Arjun and Kavya retain their existing longitudinal records; Riya has two authored visit/monitoring records with page citations. The demo visit seeder runs once per patient, so restarts preserve moved/cancelled bookings and operator changes. Future visits naturally become past visits as time passes.

Health cards show general education linked to NHS sources for the recorded conditions; they do not publish treatment or medication instructions. The emergency link opens **112** in the device dialler. Booking calendars enable only dates with eligible live availability for the selected location and specialty; the server rechecks the slot when confirming.

## Doctor day brief and patient Mia

Doctor Home shows a date-based day brief, recorded patient mix, busiest booked hour, expertise reading and an assistant restricted to the doctor's assigned appointments and curated sources. Surgery planning is explicitly **Not tracked**. Setup now gives every active doctor sample appointments without changing existing bookings.

Patient Home offers **Talk to Mia** for public city/doctor/time choices and explicit booking confirmation. For supported symptom descriptions, Mia asks about urgent concerns and adult scope before offering source-linked doctor options. General Medicine is the broad assessment option; selected recurring nasal/eye concerns and existing-condition follow-ups can also show relevant specialists. Urgent concerns show 112, while uncertain or unsupported concerns hand off for human assessment. These are synthetic navigation options, not a diagnosis or clinical clearance. Both assistants support no-key local workflows. Optional Mia symptom classification uses TypeSafe Jev through the local LiteLLM gateway; it is independently configured from consultation AI. See [assistant scope, sources and booking boundaries](docs/ASSISTANTS.md).

## Jev and request tracking

Mia's optional decision model is **`typesafe/jev-1.14`**, using native typed questions through local LangGraph → LiteLLM → OpenRouter. To enable it, add `MIA_AI_ENABLED=true`, `MIA_CLASSIFICATION_MODEL=typesafe/jev-1.14` and your `OPENROUTER_API_KEY` in your private `.env`, then use the explicit private-file startup command above. `.env.example` lists budget/rate settings; no private file is read by agents. Default startup remains offline.

Every API call has a server request ID, an OpenTelemetry trace ID and workflow/turn correlation. The shared client adds a code-generated `tracking_id` to JSON payloads (correlation headers for GET/binary requests); the API generates its own authoritative ID. IDs are never created by the model or included in its input. Mia carries workflow correlation through sign-in and appointment confirmation. Errors show a short support reference. **http://127.0.0.1:16686** opens local Jaeger; model-attempt costs/status and request metadata persist in PostgreSQL. Traces exclude symptoms, notes, transcripts and credentials. See [setup, SQL inspection and trace boundaries](docs/JEV_AND_TRACKING.md).

## Patient prescriptions and input safety

Records now accepts fictional PDF/PNG/JPEG prescriptions up to 1 MB. Unknown sources stay held for malware/structural checks and explicitly shared assigned-doctor review. Only after approval can the patient see extracted details and ask factual source questions with citations. Tampered, rejected, unready and unreviewed files cannot be explained. Local OCR supports printed images and scanned PDFs; this is not automatic proof of authenticity.

Mia batches Jev content filtering with its symptom decisions in one request. Prescription inputs reuse Jev's content question independently. The source-trust gates remain mandatory for every document question. [Patient-flow audit and remaining boundaries](docs/PATIENT_FLOW_AUDIT.md).

The LiteLLM dashboard is **http://127.0.0.1:4000/ui**. Run `docker compose --env-file docker/compose.defaults run --rm accounts dashboard` privately for its separate generated operator login. [Log queries, trace viewer and configuration](docs/JEV_AND_TRACKING.md).

## Front-desk workspace

Sign in as `frontdesk@sahyog.demo` to open **Reception desk** at `/front-desk`. This role has its own navigation, daily appointment board, patient lookup and assisted-booking form. The board includes both patient-made and reception-made appointments for assigned patients. Select a patient, clinician, date and time, then confirm; the booking is attributed to the reception account.

The default front-desk account is assigned to **Arjun Rao only**. It cannot read clinical records, medicines, notes or the audit console. It also cannot book an unassigned patient or bypass an unavailable slot. The same private scope applies to direct API requests.

## Inspect PostgreSQL

Open SQL interactively:

```sh
docker compose --env-file docker/compose.defaults exec db psql -U postgres -d postgres -X
```

Run `\dt care.*` to list tables and `\q` to exit. Clinicians, working hours, slots, clinical cases, medicines and records have named tables.

Run the complete read-only inspection script:

```sh
docker compose --env-file docker/compose.defaults exec -T db psql -U postgres -d postgres -X -v ON_ERROR_STOP=1 -f - < docs/sql/inspect.sql
```

[All SQL examples and table explanations](docs/POSTGRES.md) · [Clinical dataset and sources](data/synthetic/runtime/README.md)

## Verify, stop and restart

For source formatting, install the development tools once:

```sh
npm --prefix web ci
python3 -m pip install -r scripts/requirements-format.txt
```

Run `python3 scripts/format_code.py` to format Python, TypeScript/TSX, CSS,
application JSON/YAML and SQL migrations, or add `--check` to check without writing.
The formatter excludes synthetic datasets, secrets and generated contracts. Editor
indentation defaults are recorded in `.editorconfig`.

```sh
docker compose --env-file docker/compose.defaults run --rm check
docker compose --env-file docker/compose.defaults ps
docker compose --env-file docker/compose.defaults down
docker compose --env-file docker/compose.defaults up -d --wait
```

`down` preserves data. **`down -v` deletes local accounts and data.** Ports **3000, 4000, 8000, 16686 and 54321** must be free before startup.

Docker generates internal Auth/database credentials. The default startup needs no paid API key: live models are disabled, while local PDF extraction/OCR and malware scanning are available. The acceptance runner stops before model calls if live inference is enabled; use `python3 docker/verify_fresh.py` for an isolated no-key check without changing the running app. See [fresh-stack verification](docs/docker-fresh-check.txt) for the last recorded role/data acceptance results.

[Detailed setup/troubleshooting](docs/LOCAL_DOCKER.md) · [Verification evidence](docs/VERIFICATION.md) · [Manual test protocol](docs/MANUAL_TESTING.md) · [Architecture](docs/ARCHITECTURE.md)

## Prepare for an appointment

After booking, sign in as the patient and open **Home**. Your next appointment appears with the clinician, clinic and live date/time, including appointments booked by reception.

- Add questions or details under **A note for your doctor**, then choose **Save note**.
- Choose **Add prescription PDF** to upload and share a supplied patient-owned PDF with that appointment (up to 1 MB each, five files). Processing status appears in the card; ready prescriptions can be opened there and remain in My records.
- Saved preparation is visible to the assigned clinician. It is patient-reported information, separate from clinical notes, and sends no emergency message or notification. The linked clinician encounter displays it above the consultation transcript.

Notes and attachment links persist in PostgreSQL. If there is no future appointment, Overview offers a booking link. Use fictional files only. Unknown-source prescriptions follow the scan, explicit sharing and assigned-doctor source-review gates described above; real patient records are not supported. SQL inspection: [PostgreSQL guide](docs/POSTGRES.md#patient-appointment-preparation).
