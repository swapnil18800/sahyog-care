-- Anonymous Mia inference has its own metadata ledger; no fake actor or patient.
create table if not exists care.mia_ai_attempts (
 id text primary key,
 model text not null,
 task text not null default 'mia_symptom_decisions' check(task='mia_symptom_decisions'),
 status text not null check(status in ('reserved','completed','pending')),
 outcome text not null default 'reserved' check(outcome in ('reserved','valid','invalid_response','provider_error')),
 model_called boolean not null default false,
 reserved_usd numeric(18,9) not null check(reserved_usd>0),
 actual_usd numeric(18,9) check(actual_usd>=0),
 input_tokens integer check(input_tokens>=0),
 output_tokens integer check(output_tokens>=0),
 request_id text,
 otel_trace_id text,
 otel_span_id text,
 run_id text,
 turn_id text,
 created_at timestamptz not null default clock_timestamp(),
 completed_at timestamptz
);
create index if not exists mia_ai_attempts_created on care.mia_ai_attempts(created_at);
create index if not exists mia_ai_attempts_run on care.mia_ai_attempts(run_id) where run_id is not null;
alter table care.mia_ai_attempts enable row level security;
revoke all on care.mia_ai_attempts from public,anon,authenticated;
do $$ begin
 if not exists(select 1 from pg_policies where schemaname='care' and tablename='mia_ai_attempts' and policyname='private_api_only') then
 create policy private_api_only on care.mia_ai_attempts to care_api using(true) with check(true);
 end if;
end $$;
grant select,insert,update on care.mia_ai_attempts to care_api;

alter table care.ai_attempts add column if not exists request_id text,
 add column if not exists otel_trace_id text,
 add column if not exists otel_span_id text,
 add column if not exists run_id text,
 add column if not exists turn_id text;
create index if not exists ai_attempts_run on care.ai_attempts(run_id) where run_id is not null;
