# Sahyog Care

Local MVP for appointment booking, private medical records and clinician consultation review. It covers **type 2 diabetes, hypertension, hypothyroidism and allergic rhinitis** with natural fictional names, four medicine entries and 28 seeded records. Clinical sign-off and patient medication instructions remain withheld.

The directory has eight clinicians: two each in endocrinology, cardiology, allergy and immunology, and internal medicine. Filter by specialty or search a condition. Each profile shows its care focus; internal medicine provides primary care across the four issues. These are fictional profiles. [Specialty scope and sources](docs/CLINICIAN_DIRECTORY.md).

## Start the application

Install and start **Docker Desktop with Compose v2**, then run from this directory:

```sh
docker compose --env-file docker/compose.defaults up --build -d --wait
```

Open **http://localhost:3000**. **http://127.0.0.1:3000** also works. Keep one address during a test session; browser sign-in sessions belong to that hostname.

The first run builds and starts PostgreSQL, Auth, the gateway, API, worker and web server, loads records and creates test accounts. No host Python/Node, Supabase CLI, external API keys or manual environment configuration is required.

To apply code/configuration changes to an existing installation:

```sh
docker compose --env-file docker/compose.defaults up --build --force-recreate -d --wait
```

This preserves accounts, passwords, bookings and uploaded files. The Auth gateway allows both local browser origins above for signup and sign-in. Use this update command if an older running container reports the localhost/127.0.0.1 CORS mismatch.

## Test accounts

Display this machine's saved passwords in your private terminal:

```sh
docker compose --env-file docker/compose.defaults run --rm accounts list
```

| Email | Persona / flow |
|---|---|
| `patient@sahyog.demo` | Arjun Rao: diabetes/hypertension records, booking, upload and cited Q&A |
| `other-patient@sahyog.demo` | Kavya Menon: hypothyroidism/allergy records; cross-patient access denied |
| `caregiver@sahyog.demo` | Time-limited consent for archived document-001 only |
| `expired-caregiver@sahyog.demo` | Expired consent; records denied |
| `clinician@sahyog.demo` | Dr Meera Iyer: assigned consultation, SOAP review and medicine comparison |
| `other-clinician@sahyog.demo` | Unassigned clinician; encounter access denied |
| `frontdesk@sahyog.demo` | Reception desk: assigned-patient lookup, daily schedule and assisted booking for Arjun Rao |
| `audit@sahyog.demo` | Metadata-only audit at `/audit` |

Passwords are generated once per machine and retained in private Docker volumes. The seeded caregiver grant lasts 30 days and is not renewed on restart. Keep password-list output private.

## Create an account

**Your own patient profile:** choose **Create account**, enter a test email and matching password of at least eight characters. Local signup signs you in immediately without email delivery and creates a separate, empty patient profile. You can choose a doctor/time before signup and return to confirm it. Public passwords are hashed by Auth and never included in the operator password list.

**An operator-managed test account:**

```sh
docker compose --env-file docker/compose.defaults run --rm accounts create --role patient --email your-name@sahyog.local
docker compose --env-file docker/compose.defaults run --rm accounts list
```

Roles: `patient`, `caregiver`, `clinician`, `front-desk`, `audit`. These accounts use the selected role's existing training scope; their generated passwords are saved automatically. Public signup cannot select staff roles. A publicly registered email cannot be reassigned by the operator tool.

## Try the workflow

1. Sign in as Arjun. Choose **Dr Meera Iyer**, a date and an available time; confirm. Retrying returns the same appointment.
2. Open **My records**. Upload `data/synthetic/mvp1/v1.2/assets/prescription-101.pdf`. After processing, ask **“What status is recorded for the historical encounter?”** against `document-101` and open its citation.
3. Sign in as Dr Meera. Review the supplied consultation, create/edit a SOAP draft, simulate sign-off and compare prescription/current-use/draft medicines.

Booking uses **current database time**, a rolling seven-day window and a 15-minute lead time. Default hours are Monday–Saturday, 09:00–12:00 and 14:00–17:00 IST, with 30-minute slots. Hours are editable Postgres rows. The browser refreshes availability every 30 seconds; the server rechecks it at confirmation. The first Arjun/Dr Meera booking links the supplied consultation; existing bookings retain their times.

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

[All SQL examples and table explanations](docs/POSTGRES.md) · [Clinical dataset and sources](data/synthetic/mvp1/v1.3/README.md)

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

`down` preserves data. **`down -v` deletes local accounts and data.** Ports **3000, 8000 and 54321** must be free before startup.

Docker generates the internal Auth/database keys. No external or paid API keys are needed; model/OCR integrations are disabled.

[Detailed setup/troubleshooting](docs/LOCAL_DOCKER.md) · [Verification evidence](docs/VERIFICATION.md) · [Architecture](docs/ARCHITECTURE.md)

## Prepare for an appointment

After booking, sign in as the patient and open **Overview**. Your next appointment appears with the clinician, clinic and live date/time, including appointments booked by reception.

- Add questions or details under **A note for your doctor**, then choose **Save note**.
- Choose **Add prescription PDF** to upload and share a supplied patient-owned PDF with that appointment (up to 1 MB each, five files). Processing status appears in the card; ready prescriptions can be opened there and remain in My records.
- Saved preparation is visible to the assigned clinician. It is patient-reported information, separate from clinical notes, and sends no emergency message or notification. The linked clinician encounter displays it above the consultation transcript.

Notes and attachment links persist in PostgreSQL. If there is no future appointment, Overview offers a booking link. This local MVP retains its supplied synthetic-file intake restriction; arbitrary PDFs and real patient records are not supported. SQL inspection: [PostgreSQL guide](docs/POSTGRES.md#patient-appointment-preparation).
