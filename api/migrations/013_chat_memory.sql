-- Private, explicitly consented seven-day memory; browser roles have no grants.
create table if not exists care.chat_memories (
    id bigint generated always as identity primary key,
    actor_id text not null references care.actors (id) on delete cascade,
    flow text not null check (flow in ('doctor', 'prescription')),
    context_key text not null check (length(context_key) between 1 and 100),
    consented_at timestamptz not null default statement_timestamp(),
    expires_at timestamptz not null default statement_timestamp() + interval '7 days',
    version integer not null default 1 check (version > 0),
    text_size text not null default 'standard' check (text_size in ('standard', 'large')),
    source_signature text,
    turns jsonb not null default '[]' check (
        jsonb_typeof(turns) = 'array'
        and jsonb_array_length(turns) <= 12
        and octet_length(turns::text) <= 100000
    ),
    unique (actor_id, flow, context_key),
    check (expires_at <= consented_at + interval '7 days')
);

create index if not exists chat_memories_expiry on care.chat_memories (expires_at);

alter table care.chat_memories enable row level security;

alter table care.chat_memories force row level security;

revoke all on care.chat_memories
from
    public,
    anon,
    authenticated;

drop policy if exists chat_memory_owner on care.chat_memories;

create policy chat_memory_owner on care.chat_memories to care_api using (actor_id = current_setting('care.memory_actor', true))
with
    check (actor_id = current_setting('care.memory_actor', true));

grant
select
,
    insert,
update,
delete on care.chat_memories to care_api;

grant usage on sequence care.chat_memories_id_seq to care_api;

-- The worker can purge expired rows only; no arbitrary actor/content arguments.
create or replace function care.purge_expired_chat_memories () returns integer language plpgsql security definer
set
    search_path = '' as $$
declare removed integer;
begin
    delete from care.chat_memories where id in (
        select id from care.chat_memories where expires_at <= clock_timestamp()
        order by expires_at limit 500 for update skip locked
    );
    get diagnostics removed = row_count;
    return removed;
end $$;

revoke all on function care.purge_expired_chat_memories ()
from
    public,
    anon,
    authenticated;

grant
execute on function care.purge_expired_chat_memories () to care_api;
