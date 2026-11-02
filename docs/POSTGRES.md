# PostgreSQL: inspect and understand Sahyog Care

Open the local database terminal from this repository:

```sh
docker compose --env-file docker/compose.defaults exec db psql -U postgres -d postgres -X
```

Database: `postgres`. App schema: `care`. The operator connects through the container's local socket; no host database install or copied password is required. The app uses a restricted `care_runtime` role. No database port is published on the host. Old manual-stack port `54322` is unrelated.

To run the complete, read-only inspection script:

```sh
docker compose --env-file docker/compose.defaults exec -T db psql -U postgres -d postgres -X -v ON_ERROR_STOP=1 -f - < docs/sql/inspect.sql
```

## psql basics

```sql
\conninfo
\pset pager off
\dn
\dt care.*
\d care.doctors
\d care.doctor_schedules
\d care.slots
\d care.appointments
\d care.medical_records
\di care.*
\df care.refresh_slots
\x auto
```

Use `\q` to exit. Backslash commands need no semicolon; SQL statements do. Use `BEGIN READ ONLY;` before inspection queries and `COMMIT;` afterwards. The [PostgreSQL 16 psql manual](https://www.postgresql.org/docs/16/app-psql.html) explains these commands.

## Current tables and data ownership

| Table | Purpose |
|---|---|
| `care.clinics` | Clinic names and IANA time zone |
| `care.doctors` | Names, clinic, specialty, languages and active status used by the live directory |
| `care.doctor_schedules` | Local working hours; ISO weekday 1=Monday through 7=Sunday, appointment length and active flag |
| `care.slots` | Materialised future times; `available`, `booked` or `blocked`; origin `schedule`, `manual` or `legacy` |
| `care.appointments` | Durable confirmed bookings, creator, patient, slot, unique retry key and encounter relation |
| `care.clinical_cases` | Exactly four condition examples and their linked patient/medicine IDs |
| `care.pharmacy_catalog` | Four generic medicines, strength, formulation and evidence references; no live stock or substitution claim |
| `care.medical_records` | 28 patient-owned records: four original PDF-backed summaries/prescriptions plus 24 dated history records; exact source pages and metadata |
| `care.fixtures` | Preserved evaluation/source material, source register, original patients, authored transcripts and consent payloads in JSONB |
| `care.actors` | Verified Auth subject → application role and permitted patient IDs |
| `care.patient_profiles` | Separate private profiles created by public signup; seeded patient identities remain in fixtures |
| `care.documents` | Actual uploaded objects, processing states and extracted/mapped pages; distinct from seeded `medical_records` |
| `care.note_versions` | Append-only consultation draft/edit/review versions and hashes |
| `care.audit` | Metadata-only actions/access events |
| `care.handoffs` | Human review requests |
| `care.quotas` | Per-actor request counters |

Auth/password hashes are in the separate `auth` schema. This guide never selects credentials. Public users' plaintext passwords are not stored. Operator password-list output and database dumps must stay out of the repository.

## Inspect clinicians and clinic hours

```sql
SELECT id,name,time_zone FROM care.clinics ORDER BY id;
SELECT id,display_name,specialty,credential_label AS care_focus,clinic_id,languages,active
FROM care.doctors ORDER BY id;
SELECT id,doctor_id,weekday,starts_local,ends_local,slot_minutes,active
FROM care.doctor_schedules ORDER BY doctor_id,weekday,starts_local;
SELECT clock_timestamp() AS current_utc,
       clock_timestamp() AT TIME ZONE 'Asia/Kolkata' AS current_ist;
```

The default schedule is Monday–Saturday, 09:00–12:00 and 14:00–17:00 IST, with 30-minute appointments. These are editable database rows. `care.refresh_slots()` fills the next seven calendar days and enforces a 15-minute booking lead time. The worker refreshes every minute; directory requests refresh too. The API and DB use the actual current time; no frozen clock participates in booking or consent checks. The browser refreshes availability every 30 seconds and when its tab becomes visible.

Specialty and `credential_label` (the displayed care focus, not a verified qualification) are read from `care.doctors`. There are two default profiles in each of endocrinology, cardiology, allergy and immunology, and internal medicine. Setup upgrades only rows still carrying both old `General medicine` defaults; operator-edited specialties and focus text survive setup. See [scope and sources](CLINICIAN_DIRECTORY.md).

```sql
SELECT specialty,count(*) FROM care.doctors WHERE active GROUP BY specialty ORDER BY specialty;
SELECT id,display_name,specialty,credential_label FROM care.doctors
WHERE specialty='Endocrinology' ORDER BY id;
```

## Inspect current availability and bookings

```sql
SELECT status,origin,count(*) FROM care.slots GROUP BY status,origin;
SELECT s.id,d.display_name,c.name,
       s.starts_at AT TIME ZONE c.time_zone AS local_start,
       s.ends_at AT TIME ZONE c.time_zone AS local_end,s.status
FROM care.slots s JOIN care.doctors d ON d.id=s.doctor_id
JOIN care.clinics c ON c.id=s.clinic_id
WHERE s.starts_at > clock_timestamp()
ORDER BY s.starts_at,d.id LIMIT 30;

-- Bookable rows: lead time, active clinician, status and overlapping bookings checked.
SELECT s.id,s.doctor_id,s.starts_at,s.ends_at
FROM care.slots s JOIN care.doctors d ON d.id=s.doctor_id
WHERE d.active AND s.status='available'
AND s.starts_at>clock_timestamp()+interval '15 minutes'
AND NOT EXISTS (
 SELECT 1 FROM care.appointments a JOIN care.slots b ON b.id=a.slot_id
 WHERE b.doctor_id=s.doctor_id AND b.starts_at<s.ends_at AND b.ends_at>s.starts_at
) ORDER BY s.starts_at,s.doctor_id;

SELECT a.id,a.patient_id,d.display_name,s.starts_at,s.ends_at,a.state,a.encounter_id
FROM care.appointments a JOIN care.slots s ON s.id=a.slot_id
JOIN care.doctors d ON d.id=s.doctor_id
ORDER BY a.created_at DESC LIMIT 20;
```

Booking locks the retry key, clinician and slot; checks current hours/time, blocks and overlaps; then marks the slot booked and inserts the appointment atomically. Same-key retries return the saved booking even after its time has passed. A changed payload is rejected. Expired/claimed/blocked slots are rejected. Existing bookings retain their original times; changing schedules never moves them. Use the application/API to create appointments; direct SQL inserts bypass its actor/consent/retry rules.

## Edit names or working hours locally

Example operator edits; run only the changes you intend:

```sql
BEGIN;
UPDATE care.doctors SET display_name='Dr Meera Iyer' WHERE id='doctor-003';
-- Change Monday afternoon hours; existing bookings remain unchanged.
UPDATE care.doctor_schedules
SET ends_local='16:00'
WHERE doctor_id='doctor-003' AND weekday=1 AND starts_local='14:00';
SELECT care.refresh_slots();
COMMIT;
```

To suspend/resume a clinician's unbooked availability:

```sql
UPDATE care.doctors SET active=false WHERE id='doctor-003';
SELECT care.refresh_slots();
-- Resume later:
UPDATE care.doctors SET active=true WHERE id='doctor-003';
SELECT care.refresh_slots();
```

To block a chosen slot, copy its real ID from the availability query:

```sql
UPDATE care.slots SET status='blocked',block_reason='operator'
WHERE id='<copy-slot-id>' AND status='available';
-- Explicitly unblock it later. Schedule/current-time checks still apply at booking.
UPDATE care.slots SET status='available',block_reason=NULL
WHERE id='<copy-slot-id>' AND status='blocked' AND block_reason='operator';
```

Manual blocks survive refresh. Schedule-generated blocks use `schedule_inactive` and are restored automatically when matching hours are re-enabled. A schedule-duration change updates only unbooked generated slots. Booked times remain intact. Restarts insert missing default directory/hour rows without overwriting operator edits.

## Inspect the four conditions, medicines and source records

```sql
SELECT id,patient_id,condition,medicine_id,review_status,clinical_approved
FROM care.clinical_cases ORDER BY id;
SELECT id,generic_name,strength,form,source_ids
FROM care.pharmacy_catalog ORDER BY id;
SELECT count(*) AS total_records FROM care.medical_records;
SELECT patient_id,document_type,count(*) FROM care.medical_records
GROUP BY patient_id,document_type ORDER BY patient_id,document_type;
SELECT id,patient_id,title,recorded_on,page_count,source_version
FROM care.medical_records ORDER BY recorded_on DESC,id;
SELECT id,title,jsonb_pretty(pages) AS source_pages
FROM care.medical_records WHERE id='document-201';
SELECT id,payload->>'title' AS title,payload->>'url' AS source_url
FROM care.fixtures WHERE kind='clinical_sources' ORDER BY id;
```

Expected: five cases across four conditions, four pharmacy entries, 30 records (Arjun 14, Kavya 14, Riya 2), 12 sources. Histories cover diabetes, hypertension, hypothyroidism and allergic rhinitis only. Measurements/history are authored synthetic examples informed by the source references; they are not imported real-patient records or approved treatment guidance. The first confirmed booking for Arjun Rao with Dr Meera Iyer links the supplied consultation source to `encounter-001`; other appointments do not invent consultation transcripts.

## Inspect signup, uploads, notes and consent

```sql
SELECT id,display_name,actor_id,created_at FROM care.patient_profiles ORDER BY created_at DESC LIMIT 10;
SELECT id,role,patient_ids FROM care.actors ORDER BY id LIMIT 20;
SELECT id,patient_id,state,reason,created_at FROM care.documents ORDER BY created_at DESC LIMIT 10;
SELECT encounter_id,version,payload->>'state' AS state,hash
FROM care.note_versions ORDER BY created_at DESC LIMIT 10;
SELECT id,action,resource_id,outcome,created_at FROM care.audit ORDER BY id DESC LIMIT 20;
SELECT id,payload->>'grantee_actor_id' AS caregiver,payload->>'granted_at' AS granted_at,
       payload->>'expires_at' AS expires_at,payload->'resource_scope' AS resources
FROM care.fixtures WHERE kind='consents' ORDER BY id;
```

The local active-caregiver test grant is initialised once for 30 days and document-001 only; it is not renewed on restart. Historical consent expiry and new consent checks use actual time. The expired caregiver remains denied. An operator may explicitly issue a fresh grant for a future test; do not alter frozen evaluation files or treat a synthetic grant as real consent.

## Setup, checks, restart and inspection commands

```sh
docker compose --env-file docker/compose.defaults up --build -d --wait
docker compose --env-file docker/compose.defaults ps
docker compose --env-file docker/compose.defaults run --rm check
docker compose --env-file docker/compose.defaults exec -T db psql -U postgres -d postgres -X -v ON_ERROR_STOP=1 -f - < docs/sql/inspect.sql
docker compose --env-file docker/compose.defaults down
docker compose --env-file docker/compose.defaults up -d --wait
```

`down` preserves data. `down -v` removes accounts and records too; it is not an upgrade command. Existing sign-ins, uploads, bookings and signed-note history survive this additive migration. See [003_live_scheduling.sql](../api/migrations/003_live_scheduling.sql) for the exact schema/function/index/grant definitions and [scheduling.py](../api/app/services/scheduling.py) for the initial data import. Past source files remain preserved for citation history; the live directory reads the operational tables.

## Front-desk operational view

The reception UI calls `GET /api/v1/front-desk/workspace?date=YYYY-MM-DD`. The API verifies the front-desk role and uses its server-held patient IDs. It returns only names and appointment administration fields, including patient/self versus reception booking source. The date is interpreted in IST. Responses are bounded to 500 rows; the UI indicates truncation. Front desk has no clinical-record/medicine/note/audit access.

Inspect the existing default scope and daily roster without changing grants:

```sql
SELECT id,role,patient_ids FROM care.actors WHERE id='front_desk-001';

WITH desk AS (
 SELECT jsonb_array_elements_text(patient_ids) AS patient_id
 FROM care.actors WHERE id='front_desk-001' AND role='front_desk'
)
SELECT a.id,a.patient_id,d.display_name AS clinician,c.name AS clinic,
       s.starts_at AT TIME ZONE 'Asia/Kolkata' AS local_start,a.state,
       CASE WHEN creator.role='front_desk' THEN 'Reception'
            WHEN creator.role='patient' THEN 'Patient' ELSE 'Staff' END AS booked_via
FROM care.appointments a JOIN desk ON desk.patient_id=a.patient_id
JOIN care.slots s ON s.id=a.slot_id
JOIN care.doctors d ON d.id=s.doctor_id
JOIN care.clinics c ON c.id=s.clinic_id
JOIN care.actors creator ON creator.id=a.actor_id
WHERE (s.starts_at AT TIME ZONE 'Asia/Kolkata')::date
    =(clock_timestamp() AT TIME ZONE 'Asia/Kolkata')::date
ORDER BY s.starts_at;

SELECT actor_id,action,resource_id,created_at FROM care.audit
WHERE action IN ('front_desk_booking','front_desk_schedule')
ORDER BY created_at DESC LIMIT 20;
```

No new table or automatic patient-scope expansion is introduced. The API projects administrative columns from the existing appointment/slot/directory tables. Assisted-booking audit attribution derives from the verified actor role, including when a client omits the override flag. A same-key retry preserves the original booking and does not append duplicate booking events.

## Patient appointment preparation

The overview selects the earliest future confirmed booking for the verified patient's permitted IDs, including reception-created appointments. All dates come from the slot and clinic rows. Two additional private tables keep preparation separate from clinical notes:

| Table | Purpose |
|---|---|
| `care.appointment_preparations` | One patient-reported note per appointment; up to 2,000 characters, explicit revision and save time |
| `care.appointment_documents` | Up to five explicitly shared uploaded documents per appointment; retries do not duplicate a link |

```sql
\d care.appointment_preparations
\d care.appointment_documents
-- Metadata-only inspection; deliberately avoid printing note text or page contents.
SELECT a.id,a.patient_id,d.display_name AS clinician,s.starts_at,p.version,
       char_length(p.note) AS note_characters,p.updated_at
FROM care.appointments a
JOIN care.slots s ON s.id=a.slot_id
JOIN care.doctors d ON d.id=s.doctor_id
LEFT JOIN care.appointment_preparations p ON p.appointment_id=a.id
ORDER BY s.starts_at,a.id;
SELECT ad.appointment_id,ad.document_id,ad.added_at,d.state
FROM care.appointment_documents ad
JOIN care.documents d ON d.id=ad.document_id
ORDER BY ad.added_at DESC;
```

Only the owning patient may save notes or attach a document, and only before the appointment ends. The patient and assigned slot clinician can read the preparation and attached ready pages. Staff, caregivers and other patients/clinicians are denied. Browser database roles have no grants; the API enforces the appointment and patient scope. Notes never enter general logs, the supplied transcript, clinical note versions or medication instructions. Conflicting note saves return 409 and preserve the browser draft until the patient reloads the latest revision. Uploaded files retain the existing private intake, integrity and fixture-only limitations.
## Patient appointment lifecycle — 1 November 2026

`care.clinics.city` stores Pune/Hyderabad for the two current synthetic clinics. The explicit bootstrap initializes cities on a first install; migration 005 updates only known legacy clinic names and blank city fields, preserving operator edits.

`care.appointments` retains cancelled bookings, a revision `version` and the original slot ID for booking retry matching. A partial unique index permits only one `booked` appointment per slot while allowing cancelled history. `care.booking_changes` records metadata-only cancel/reschedule transitions with old/new slot IDs, attributed actor, expected version and a replayable result. API grants are select/insert only on change history and column-scoped updates on appointments; browser roles have no grants.

Patient list queries scope by verified patient relationship, including reception-made bookings. Only the owner can cancel or reschedule before the appointment starts. Rescheduling stays with the same doctor and preserves the appointment/encounter/preparation IDs. New times still require the current schedule, 15-minute lead, seven-day window, active doctor and server-side availability checks. Doctor locks serialize claim/release, revision checks reject stale mutations, and preparation locks prevent simultaneous edits from racing cancellation. Mock reminder timestamps are derived from appointment time; no external delivery or reminder worker exists.

Migration 006 removes unused fixture copies; named operational and clinical tables remain authoritative. The standalone `api/seed.json` supplies selected fresh-install data and preserves source provenance. Retired v1/v1.1 archives are no longer runtime dependencies.
