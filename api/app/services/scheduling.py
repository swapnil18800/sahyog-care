"""Operational scheduling. PostgreSQL owns time, hours, availability and locking."""

from psycopg.types.json import Jsonb


def seed_operational(db, tables):
    for clinic in tables["clinics"]:
        db.execute(
            "insert into care.clinics(id,name,time_zone,city) values(%s,%s,%s,%s) on conflict do nothing",
            (clinic["id"], clinic["name"], clinic["time_zone"], clinic["city"]),
        )
    for doctor in tables["doctors"]:
        created = db.execute(
            "insert into care.doctors(id,clinic_id,display_name,specialty,languages,credential_label) values(%s,%s,%s,%s,%s,%s) on conflict do nothing returning id",
            (
                doctor["id"],
                doctor["clinic_id"],
                doctor["display_name"],
                doctor["specialty"],
                doctor["languages"],
                doctor["credential_label"],
            ),
        ).fetchone()
        # Upgrade only the previous generic defaults. Preserve operator-edited
        # specialties, names, hours and every booked slot on subsequent setup.
        db.execute(
            "update care.doctors set specialty=%s,credential_label=%s where id=%s and specialty='General medicine' and credential_label='General medicine'",
            (doctor["specialty"], doctor["credential_label"], doctor["id"]),
        )
        if created:
            for weekday in range(1, 7):
                for start, end in [("09:00", "12:00"), ("14:00", "17:00")]:
                    db.execute(
                        "insert into care.doctor_schedules(doctor_id,weekday,starts_local,ends_local) values(%s,%s,%s,%s) on conflict do nothing",
                        (doctor["id"], weekday, start, end),
                    )
    # Historical appointments retain their original time and clinical source relation.
    for slot in tables.get("slots", []):
        if not db.execute(
            "select 1 from care.appointments where slot_id=%s", (slot["id"],)
        ).fetchone():
            continue
        db.execute(
            "insert into care.slots(id,doctor_id,clinic_id,starts_at,ends_at,status,origin) values(%s,%s,%s,%s,%s,'blocked','legacy') on conflict do nothing",
            (
                slot["id"],
                slot["doctor_id"],
                slot["clinic_id"],
                slot["starts_at"],
                slot["ends_at"],
            ),
        )
    db.execute(
        "update care.slots s set status='booked' from care.appointments a where a.slot_id=s.id and a.state='booked' and s.status<>'booked'"
    )
    # Additive FK, after existing slot IDs have been imported.
    if not db.execute(
        "select 1 from pg_constraint where conname='appointments_slot_fk' and conrelid='care.appointments'::regclass"
    ).fetchone():
        db.execute(
            "alter table care.appointments add constraint appointments_slot_fk foreign key(slot_id) references care.slots(id)"
        )
    for med in tables["pharmacy_catalog"]:
        db.execute(
            "insert into care.pharmacy_catalog(id,generic_name,strength,form,source_ids) values(%s,%s,%s,%s,%s) on conflict(id) do update set generic_name=excluded.generic_name,strength=excluded.strength,form=excluded.form,source_ids=excluded.source_ids",
            (
                med["id"],
                med["generic_name"],
                med["strength"],
                med["form"],
                med["source_ids"],
            ),
        )
    for case in tables["clinical_cases"]:
        db.execute(
            "insert into care.clinical_cases(id,patient_id,condition,medicine_id,source_ids) values(%s,%s,%s,%s,%s) on conflict(id) do update set condition=excluded.condition,source_ids=excluded.source_ids",
            (
                case["id"],
                case["patient_id"],
                case["condition"],
                case["medicine_id"],
                case["source_ids"],
            ),
        )
    for doc in tables["documents"]:
        if doc.get("archived"):
            continue
        pages = [p for p in tables["pages"] if p["document_id"] == doc["id"]]
        db.execute(
            "insert into care.medical_records(id,patient_id,title,document_type,recorded_on,page_count,pages,sha256,size_bytes,mime,source_version,source_ids) values(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) on conflict(id) do nothing",
            (
                doc["id"],
                doc["patient_id"],
                doc["title"],
                doc["document_type"],
                doc.get(
                    "recorded_on",
                    (
                        "2026-10-20"
                        if doc["patient_id"] == "patient-001"
                        else "2026-10-21"
                    ),
                ),
                len(pages),
                Jsonb(pages),
                doc["sha256"],
                doc["size_bytes"],
                doc["mime"],
                doc["schema_version"],
                doc.get("source_ids", []),
            ),
        )
    db.execute(
        """insert into care.fixtures(kind,id,payload)
      select 'consents','local-active-consent',jsonb_build_object(
        'id','local-active-consent','patient_id','patient-001','grantee_actor_id','caregiver-001',
        'purpose','record_qa','resource_scope',jsonb_build_array('document-001'),
        'granted_at',clock_timestamp()-interval '1 minute','expires_at',clock_timestamp()+interval '30 days','revoked_at',null)
      on conflict do nothing"""
    )
    db.execute("select care.refresh_slots()")
