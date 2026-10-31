-- Patient-reported preparation stays separate from clinician-authored notes.
create table if not exists care.appointment_preparations (
    appointment_id text primary key references care.appointments (id),
    note text not null check (char_length(note) <= 2000),
    version integer not null check (version > 0),
    updated_at timestamptz not null default clock_timestamp()
);

create table if not exists care.appointment_documents (
    appointment_id text not null references care.appointments (id),
    document_id text not null references care.documents (id),
    added_at timestamptz not null default clock_timestamp(),
    primary key (appointment_id, document_id)
);

create index if not exists appointment_documents_document on care.appointment_documents (document_id);

revoke all on care.appointment_preparations,
care.appointment_documents
from
    public,
    anon,
    authenticated;

grant
select
,
    insert on care.appointment_preparations,
    care.appointment_documents to care_api;

grant
update (note, version, updated_at) on care.appointment_preparations to care_api;

do $$ declare t text; begin
 foreach t in array array['appointment_preparations','appointment_documents'] loop
 execute format('alter table care.%I enable row level security',t);
 if not exists(select 1 from pg_policies where schemaname='care' and tablename=t and policyname='private_api_only') then
 execute format('create policy private_api_only on care.%I to care_api using(true) with check(true)',t);
 end if;
 end loop;
end $$;
