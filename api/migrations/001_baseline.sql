-- API-only schema. No anon/authenticated grants, even when API uses an elevated role.
create schema if not exists care;

create table if not exists care.actors (
    id text primary key,
    subject uuid unique,
    role text not null check (
        role in (
            'patient',
            'caregiver',
            'doctor',
            'front_desk',
            'compliance'
        )
    ),
    patient_ids jsonb not null default '[]',
    doctor_id text
);

create table if not exists care.fixtures (
    kind text not null,
    id text not null,
    payload jsonb not null,
    primary key (kind, id)
);

create table if not exists care.appointments (
    id text primary key,
    actor_id text not null references care.actors (id),
    patient_id text not null,
    slot_id text not null unique,
    idempotency_key text not null unique,
    encounter_id text not null unique,
    state text not null default 'booked',
    created_at timestamptz not null default now()
);

create index if not exists appointments_patient on care.appointments (patient_id);

create table if not exists care.documents (
    id text primary key,
    patient_id text not null,
    actor_id text not null references care.actors (id),
    object_key text unique not null,
    sha256 text not null,
    size_bytes bigint not null check (size_bytes between 1 and 20000000),
    mime text not null,
    state text not null check (
        state in (
            'received',
            'validating',
            'processing',
            'ready',
            'needs_review',
            'rejected'
        )
    ),
    reason text,
    pages jsonb not null default '[]',
    created_at timestamptz not null default now()
);

create index if not exists documents_patient on care.documents (patient_id);

create table if not exists care.note_versions (
    id text primary key,
    encounter_id text not null,
    version integer not null,
    payload jsonb not null,
    hash text not null,
    actor_id text not null references care.actors (id),
    created_at timestamptz not null default now(),
    unique (encounter_id, version)
);

create index if not exists note_encounter on care.note_versions (encounter_id, version desc);

create table if not exists care.audit (
    id bigint generated always as identity primary key,
    actor_id text,
    action text not null,
    resource_id text,
    outcome text not null,
    trace_id uuid not null,
    created_at timestamptz not null default now()
);

create table if not exists care.quotas (
    actor_id text not null,
    bucket bigint not null,
    count integer not null,
    primary key (actor_id, bucket)
);

create table if not exists care.handoffs (
    id uuid primary key,
    actor_id text not null,
    patient_id text not null,
    state text not null default 'human_review_requested',
    created_at timestamptz not null default now()
);

-- Append-only note versions: edits, rejection and simulation each create a new row.
create or replace function care.immutable_note () returns trigger language plpgsql as $$ begin raise exception 'Note versions are immutable'; end; $$;

drop trigger if exists note_immutable on care.note_versions;

create trigger note_immutable before
update
or delete on care.note_versions for each row
execute function care.immutable_note ();

revoke all on schema care
from
    public;

revoke all on all tables in schema care
from
    public;

do $$ declare t text; begin
 foreach t in array array['actors','fixtures','appointments','documents','note_versions','audit','quotas','handoffs'] loop
 execute format('alter table care.%I enable row level security',t);
 end loop;
end $$;

-- No browser policies by design. API role accesses this private schema, with explicit
-- per-operation authorization. Supabase service/admin roles can bypass RLS.
-- Optional least-privilege login can be granted this group role by the operator.
do $$ begin if not exists(select 1 from pg_roles where rolname='care_api') then create role care_api nologin; end if; end $$;

grant usage on schema care to care_api;

grant
select
    on all tables in schema care to care_api;

grant insert on care.appointments,
care.documents,
care.note_versions,
care.audit,
care.quotas,
care.handoffs to care_api;

grant
update on care.documents,
care.quotas to care_api;

grant usage,
select
    on all sequences in schema care to care_api;

do $$ declare t text; begin
 foreach t in array array['actors','fixtures','appointments','documents','note_versions','audit','quotas','handoffs'] loop
 if not exists(select 1 from pg_policies where schemaname='care' and tablename=t and policyname='private_api_only') then
 execute format('create policy private_api_only on care.%I to care_api using (true) with check (true)',t);
 end if;
 end loop;
end $$;

-- Application actor enforcement stays in services. Never grant care_api to anon/authenticated.
