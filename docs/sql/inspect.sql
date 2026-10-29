-- Read-only inspection. No Auth credentials or password hashes are selected.
\pset pager off
\conninfo
\dt care.*
BEGIN READ ONLY;
SELECT clock_timestamp() AS server_now, current_setting('TimeZone') AS database_timezone;
SELECT id,name,time_zone FROM care.clinics ORDER BY id;
SELECT id,display_name,specialty,clinic_id,active FROM care.doctors ORDER BY id;
SELECT doctor_id,weekday,starts_local,ends_local,slot_minutes,active FROM care.doctor_schedules ORDER BY doctor_id,weekday,starts_local;
SELECT status,origin,count(*) FROM care.slots GROUP BY status,origin ORDER BY status,origin;
SELECT s.id,d.display_name,c.name AS clinic,s.starts_at AT TIME ZONE c.time_zone AS local_start,s.ends_at AT TIME ZONE c.time_zone AS local_end,s.status
FROM care.slots s JOIN care.doctors d ON d.id=s.doctor_id JOIN care.clinics c ON c.id=s.clinic_id
WHERE s.starts_at>clock_timestamp() ORDER BY s.starts_at,d.id LIMIT 30;
SELECT id,patient_id,slot_id,encounter_id,state,created_at FROM care.appointments ORDER BY created_at DESC LIMIT 20;
SELECT id,patient_id,condition,medicine_id,clinical_approved FROM care.clinical_cases ORDER BY id;
SELECT id,generic_name,strength,form,source_ids FROM care.pharmacy_catalog ORDER BY id;
SELECT patient_id,document_type,count(*) FROM care.medical_records GROUP BY patient_id,document_type ORDER BY patient_id,document_type;
SELECT id,patient_id,title,recorded_on,page_count,source_version FROM care.medical_records ORDER BY patient_id,recorded_on DESC,id;
SELECT id,payload->>'title' AS title,payload->>'url' AS source_url FROM care.fixtures WHERE kind='clinical_sources' ORDER BY id;
SELECT id,actor_id,display_name,created_at FROM care.patient_profiles ORDER BY created_at DESC LIMIT 10;
SELECT id,patient_id,state,reason FROM care.documents ORDER BY created_at DESC LIMIT 10;
SELECT encounter_id,version,payload->>'state' AS state,hash FROM care.note_versions ORDER BY created_at DESC LIMIT 10;
-- Preparation metadata only: never print patient note text or attached page contents.
SELECT appointment_id,version,char_length(note) AS note_characters,updated_at FROM care.appointment_preparations ORDER BY updated_at DESC LIMIT 20;
SELECT ad.appointment_id,ad.document_id,ad.added_at,d.state FROM care.appointment_documents ad JOIN care.documents d ON d.id=ad.document_id ORDER BY ad.added_at DESC LIMIT 20;
COMMIT;
