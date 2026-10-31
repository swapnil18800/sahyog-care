-- Public registration owns a new private patient profile, never a demo patient's records.
create table if not exists care.patient_profiles (
    id text primary key,
    actor_id text not null unique references care.actors (id),
    display_name text not null default 'My patient profile',
    created_at timestamptz not null default now()
);

alter table care.patient_profiles enable row level security;

revoke all on care.patient_profiles
from
    public;

grant
select
    on care.patient_profiles to care_api;

do $$ begin
 if not exists(select 1 from pg_policies where schemaname='care' and tablename='patient_profiles' and policyname='private_api_only') then
 create policy private_api_only on care.patient_profiles to care_api using (true);
 end if;
end $$;

-- Only the trusted API role may call this after provider verification. Its inputs cannot
-- select a role, doctor, patient ID or another subject's records. Existing staff mappings
-- are returned unchanged. A narrow definer avoids giving runtime INSERT on actors.
create or replace function care.ensure_patient_actor (verified_subject uuid) returns jsonb language plpgsql security definer
set
    search_path = '' as $$
declare resolved care.actors; patient_id text;
begin
 perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended('registration:' || verified_subject::text, 0));
 select * into resolved from care.actors where subject=verified_subject;
 if found then return pg_catalog.to_jsonb(resolved); end if;
 patient_id := 'patient-' || verified_subject::text;
 insert into care.actors(id,subject,role,patient_ids,doctor_id)
 values('patient-actor-' || verified_subject::text,verified_subject,'patient',pg_catalog.jsonb_build_array(patient_id),null)
 returning * into resolved;
 insert into care.patient_profiles(id,actor_id) values(patient_id,resolved.id);
 return pg_catalog.to_jsonb(resolved);
end $$;

revoke all on function care.ensure_patient_actor (uuid)
from
    public;

grant
execute on function care.ensure_patient_actor (uuid) to care_api;
