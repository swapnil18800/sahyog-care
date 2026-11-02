-- Patient booking lifecycle; retain cancelled history and reuse released times.
alter table care.clinics add column if not exists city text not null default '';
update care.clinics set city=case id when 'clinic-001' then 'Pune' when 'clinic-002' then 'Hyderabad' end
where city='' and id in ('clinic-001','clinic-002');
-- Replace only the known original demo clinic names; retain operator edits.
update care.clinics set name='Sahyog Care Pune' where id='clinic-001' and name='Sahyog Care Indiranagar';
update care.clinics set name='Sahyog Care Hyderabad' where id='clinic-002' and name='Sahyog Care Jayanagar';
alter table care.appointments add column if not exists version integer not null default 1 check(version>0);
alter table care.appointments add column if not exists original_slot_id text;
update care.appointments set original_slot_id=slot_id where original_slot_id is null;
alter table care.appointments drop constraint if exists appointments_slot_id_key;
create unique index if not exists appointments_active_slot on care.appointments(slot_id) where state='booked';
create index if not exists appointments_patient_state on care.appointments(patient_id,state);
create table if not exists care.booking_changes (
 idempotency_key text primary key,
 appointment_id text not null references care.appointments(id),
 actor_id text not null references care.actors(id),
 action text not null check(action in ('cancel','reschedule')),
 expected_version integer not null,
 old_slot_id text not null references care.slots(id),
 new_slot_id text references care.slots(id),
 result jsonb not null,
 created_at timestamptz not null default clock_timestamp()
);
create index if not exists booking_changes_appointment on care.booking_changes(appointment_id,created_at);
alter table care.booking_changes enable row level security;
revoke all on care.booking_changes from public,anon,authenticated;
grant select,insert on care.booking_changes to care_api;
grant update(slot_id,state,version) on care.appointments to care_api;
do $$ begin
 if not exists(select 1 from pg_policies where schemaname='care' and tablename='booking_changes' and policyname='private_api_only') then
 create policy private_api_only on care.booking_changes to care_api using(true) with check(true);
 end if;
end $$;
-- Every setup replays migrations; indexes/policies and the function are idempotent.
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
 and not exists(select 1 from care.appointments a where a.slot_id=care.slots.id and a.state='booked');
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

