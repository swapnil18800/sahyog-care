-- Metadata only: no URLs, queries, prompts, patient identifiers or headers.
create table if not exists care.request_events (
 request_id uuid primary key,
 workflow_id uuid not null,
 turn_id uuid not null,
 otel_trace_id text not null check(otel_trace_id ~ '^[0-9a-f]{32}$'),
 otel_span_id text not null check(otel_span_id ~ '^[0-9a-f]{16}$'),
 method text not null check(method in ('GET','POST','PUT','PATCH','DELETE','HEAD','OPTIONS','OTHER')),
 route text not null check(length(route) <= 180),
 status_code integer not null check(status_code between 100 and 599),
 duration_ms bigint not null check(duration_ms >= 0),
 created_at timestamptz not null default clock_timestamp()
);
create index if not exists request_events_created on care.request_events(created_at);
create index if not exists request_events_workflow on care.request_events(workflow_id,created_at);
create index if not exists request_events_trace on care.request_events(otel_trace_id);
alter table care.request_events enable row level security;
revoke all on care.request_events from public,anon,authenticated;
do $$ begin
 if not exists(select 1 from pg_policies where schemaname='care' and tablename='request_events' and policyname='private_api_only') then
 create policy private_api_only on care.request_events to care_api using(true) with check(true);
 end if;
end $$;
grant select,insert on care.request_events to care_api;
