-- Consultation state is appointment-scoped; raw audio is never persisted.
create table if not exists care.consultations (
 id text primary key,
 appointment_id text not null unique references care.appointments(id),
 patient_id text not null,
 doctor_id text not null references care.doctors(id),
 creator_actor_id text not null references care.actors(id),
 state text not null default 'recording' check(state in ('recording','draft','signed')),
 version integer not null default 1 check(version>0),
 transcript text not null default '' check(length(transcript)<=40000),
 soap jsonb,
 mode text not null default 'awaiting_transcript',
 processing_token text,
 processing_started_at timestamptz,
 recording_consent boolean not null check(recording_consent),
 reviewed boolean not null default false,
 clinical_approved boolean not null default false check(not clinical_approved),
 signature_kind text check(signature_kind is null or signature_kind='simulated_clinician_attestation'),
 signer_actor_id text references care.actors(id),
 signed_at timestamptz,
 created_at timestamptz not null default clock_timestamp(),
 updated_at timestamptz not null default clock_timestamp(),
 check(state<>'signed' or (reviewed and signed_at is not null and signature_kind is not null and signer_actor_id is not null))
);
create index if not exists consultations_patient_signed on care.consultations(patient_id,signed_at desc) where state='signed';
create index if not exists consultations_doctor on care.consultations(doctor_id);
create index if not exists consultations_creator on care.consultations(creator_actor_id);
create index if not exists consultations_signer on care.consultations(signer_actor_id);
create table if not exists care.consultation_versions (
 consultation_id text not null references care.consultations(id),
 version integer not null,
 actor_id text not null references care.actors(id),
 payload jsonb not null,
 hash text not null,
 created_at timestamptz not null default clock_timestamp(),
 primary key(consultation_id,version)
);
create index if not exists consultation_versions_actor on care.consultation_versions(actor_id);
create table if not exists care.ai_attempts (
 id text primary key,
 consultation_id text not null references care.consultations(id),
 actor_id text not null references care.actors(id),
 task text not null check(task in ('consultation_transcription','consultation_soap')),
 model text not null,
 status text not null check(status in ('reserved','completed','pending','failed')),
 reserved_usd numeric(18,9) not null check(reserved_usd>0),
 actual_usd numeric(18,9) check(actual_usd>=0),
 input_tokens integer check(input_tokens>=0),
 output_tokens integer check(output_tokens>=0),
 created_at timestamptz not null default clock_timestamp(),
 completed_at timestamptz
);
alter table care.ai_attempts alter column reserved_usd type numeric(18,9), alter column actual_usd type numeric(18,9);
create index if not exists ai_attempts_daily on care.ai_attempts(created_at);
create index if not exists ai_attempts_consultation on care.ai_attempts(consultation_id);
create index if not exists ai_attempts_actor on care.ai_attempts(actor_id);
create or replace function care.guard_signed_consultation() returns trigger language plpgsql set search_path='' as $$
begin
 if old.state='signed' then raise exception 'Signed consultation is immutable'; end if;
 if tg_op='DELETE' then return old; end if;
 return new;
end $$;
drop trigger if exists signed_consultation_immutable on care.consultations;
create trigger signed_consultation_immutable before update or delete on care.consultations for each row execute function care.guard_signed_consultation();
create or replace function care.guard_consultation_version() returns trigger language plpgsql set search_path='' as $$
begin raise exception 'Consultation versions are append-only'; end $$;
drop trigger if exists consultation_version_immutable on care.consultation_versions;
create trigger consultation_version_immutable before update or delete on care.consultation_versions for each row execute function care.guard_consultation_version();
do $$ declare t text; begin
 foreach t in array array['consultations','consultation_versions','ai_attempts'] loop
 execute format('alter table care.%I enable row level security',t);
 execute format('revoke all on care.%I from public,anon,authenticated',t);
 if not exists(select 1 from pg_policies where schemaname='care' and tablename=t and policyname='private_api_only') then
 execute format('create policy private_api_only on care.%I to care_api using(true) with check(true)',t);
 end if;
 end loop;
end $$;
grant select,insert,update on care.consultations,care.ai_attempts to care_api;
grant select,insert on care.consultation_versions to care_api;
