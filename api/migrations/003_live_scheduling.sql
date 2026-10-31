-- Operational directory and schedules. Historical fixture IDs remain intact.
create table if not exists care.clinics (
    id text primary key,
    name text not null,
    time_zone text not null default 'Asia/Kolkata'
);

create table if not exists care.doctors (
    id text primary key,
    clinic_id text not null references care.clinics (id),
    display_name text not null,
    specialty text not null,
    languages text[] not null default array['en'],
    credential_label text not null,
    active boolean not null default true
);

create table if not exists care.doctor_schedules (
    id bigint generated always as identity primary key,
    doctor_id text not null references care.doctors (id),
    weekday smallint not null check (weekday between 1 and 7),
    starts_local time not null,
    ends_local time not null,
    slot_minutes smallint not null default 30 check (slot_minutes between 10 and 120),
    active boolean not null default true,
    check (ends_local > starts_local),
    unique (doctor_id, weekday, starts_local)
);

create table if not exists care.slots (
    id text primary key,
    doctor_id text not null references care.doctors (id),
    clinic_id text not null references care.clinics (id),
    starts_at timestamptz not null,
    ends_at timestamptz not null,
    status text not null default 'available' check (status in ('available', 'booked', 'blocked')),
    origin text not null default 'manual' check (origin in ('schedule', 'manual', 'legacy')),
    block_reason text,
    created_at timestamptz not null default now(),
    check (ends_at > starts_at),
    unique (doctor_id, starts_at)
);

do $$ begin
 if not exists(select 1 from pg_constraint where conname='doctors_clinic_pair' and conrelid='care.doctors'::regclass) then
 alter table care.doctors add constraint doctors_clinic_pair unique(id,clinic_id);
 end if;
 if not exists(select 1 from pg_constraint where conname='slots_doctor_clinic_fk' and conrelid='care.slots'::regclass) then
 alter table care.slots add constraint slots_doctor_clinic_fk foreign key(doctor_id,clinic_id) references care.doctors(id,clinic_id);
 end if;
end $$;

create index if not exists slots_available_time on care.slots (starts_at, doctor_id)
where
    status = 'available';

create index if not exists schedules_doctor on care.doctor_schedules (doctor_id)
where
    active;

-- Current clinical data has named tables for direct SQL inspection.
create table if not exists care.pharmacy_catalog (
    id text primary key,
    generic_name text not null,
    strength text not null,
    form text not null,
    source_ids text[] not null,
    clinical_approved boolean not null default false check (not clinical_approved)
);

create table if not exists care.clinical_cases (
    id text primary key,
    patient_id text not null,
    condition text not null,
    medicine_id text not null references care.pharmacy_catalog (id),
    source_ids text[] not null,
    review_status text not null default 'needs_clinician_review',
    clinical_approved boolean not null default false check (not clinical_approved)
);

create index if not exists clinical_cases_patient on care.clinical_cases (patient_id);

create table if not exists care.medical_records (
    id text primary key,
    patient_id text not null,
    title text not null,
    document_type text not null,
    recorded_on date not null,
    page_count integer not null check (page_count > 0),
    pages jsonb not null,
    sha256 text not null,
    size_bytes bigint not null,
    mime text not null,
    source_version text not null,
    source_ids text[] not null default '{}',
    review_status text not null default 'needs_clinician_review',
    clinical_approved boolean not null default false check (not clinical_approved)
);

create index if not exists medical_records_patient on care.medical_records (patient_id, recorded_on desc);

-- Materialise a rolling seven-day window from local clinic hours. No caller-controlled
-- clock, roles or arbitrary writes. Manual blocks and booked/past rows survive refresh.
create or replace function care.refresh_slots () returns void language plpgsql security definer
set
    search_path = '' as $$
declare current_instant timestamptz := pg_catalog.clock_timestamp();
begin
 perform pg_catalog.pg_advisory_xact_lock(73003001);
 with candidates as (
  select d.id as doctor_id,d.clinic_id,
    ((day.local_date+s.starts_local)+n.i*pg_catalog.make_interval(mins=>s.slot_minutes)) at time zone c.time_zone as starts_at,
    ((day.local_date+s.starts_local)+(n.i+1)*pg_catalog.make_interval(mins=>s.slot_minutes)) at time zone c.time_zone as ends_at
  from care.doctors d join care.clinics c on c.id=d.clinic_id
  join care.doctor_schedules s on s.doctor_id=d.id and s.active
  cross join lateral (select (current_instant at time zone c.time_zone)::date + g.i as local_date from pg_catalog.generate_series(0,6) g(i)) day
  cross join lateral pg_catalog.generate_series(0,(extract(epoch from(s.ends_local-s.starts_local))/60/s.slot_minutes)::integer-1) n(i)
  where d.active and extract(isodow from day.local_date)=s.weekday
 )
 insert into care.slots(id,doctor_id,clinic_id,starts_at,ends_at,origin)
 select distinct on(doctor_id,starts_at) 'slot-'||pg_catalog.md5(doctor_id||extract(epoch from starts_at)::text),doctor_id,clinic_id,starts_at,ends_at,'schedule'
 from candidates where starts_at>current_instant+interval '15 minutes'
 order by doctor_id,starts_at,ends_at
 on conflict(doctor_id,starts_at) do update set ends_at=excluded.ends_at,status='available',block_reason=null,origin='schedule'
 where ((care.slots.origin='schedule' and (care.slots.status='available' or care.slots.block_reason='schedule_inactive')) or (care.slots.origin='legacy' and care.slots.status='blocked'))
 and (care.slots.ends_at is distinct from excluded.ends_at or care.slots.status='blocked')
 and not exists(select 1 from care.appointments a where a.slot_id=care.slots.id);
 -- A schedule/doctor edit takes effect for already-generated unbooked slots too.
 update care.slots sl set status='blocked',block_reason='schedule_inactive'
 where sl.origin='schedule' and sl.status='available' and sl.starts_at>current_instant
 and not exists(select 1 from care.doctors d join care.clinics c on c.id=d.clinic_id
 join care.doctor_schedules s on s.doctor_id=d.id and s.active
 where d.id=sl.doctor_id and d.active and c.id=sl.clinic_id
 and extract(isodow from sl.starts_at at time zone c.time_zone)=s.weekday
 and (sl.starts_at at time zone c.time_zone)::time>=s.starts_local
 and (sl.ends_at at time zone c.time_zone)::time<=s.ends_local
 and extract(epoch from(sl.ends_at-sl.starts_at))/60=s.slot_minutes
 and mod(extract(epoch from((sl.starts_at at time zone c.time_zone)::time-s.starts_local))/60,s.slot_minutes)=0);
end $$;

revoke all on function care.refresh_slots ()
from
    public;

grant
execute on function care.refresh_slots () to care_api;

revoke all on care.clinics,
care.doctors,
care.doctor_schedules,
care.slots,
care.pharmacy_catalog,
care.clinical_cases,
care.medical_records
from
    public;

grant
select
    on care.clinics,
    care.doctors,
    care.doctor_schedules,
    care.slots,
    care.pharmacy_catalog,
    care.clinical_cases,
    care.medical_records to care_api;

grant
update (status) on care.slots to care_api;

do $$ declare t text; begin
 foreach t in array array['clinics','doctors','doctor_schedules','slots','pharmacy_catalog','clinical_cases','medical_records'] loop
 execute format('alter table care.%I enable row level security',t);
 if not exists(select 1 from pg_policies where schemaname='care' and tablename=t and policyname='private_api_only') then
 execute format('create policy private_api_only on care.%I to care_api using(true) with check(true)',t);
 end if;
 end loop;
end $$;
