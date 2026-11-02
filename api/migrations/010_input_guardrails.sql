-- Public and patient input moderation accounting; content is never persisted here.
create table if not exists care.guardrail_ai_attempts (
    id text primary key,
    task text not null default 'patient_input_guardrail' check (task = 'patient_input_guardrail'),
    purpose text not null check (
        purpose in (
            'symptoms',
            'prescription_question',
            'prescription_extraction'
        )
    ),
    model text not null,
    status text not null check (status in ('reserved', 'completed', 'pending')),
    outcome text not null default 'reserved' check (
        outcome in (
            'reserved',
            'safe',
            'blocked',
            'needs_review',
            'provider_error',
            'invalid_response'
        )
    ),
    model_called boolean not null default false,
    reserved_usd numeric(18, 9) not null check (reserved_usd > 0),
    actual_usd numeric(18, 9) check (actual_usd >= 0),
    input_tokens integer check (input_tokens >= 0),
    output_tokens integer check (output_tokens >= 0),
    request_id text,
    otel_trace_id text,
    otel_span_id text,
    run_id text,
    turn_id text,
    created_at timestamptz not null default clock_timestamp(),
    completed_at timestamptz
);

create index if not exists guardrail_attempts_created on care.guardrail_ai_attempts (created_at);

create index if not exists guardrail_attempts_run on care.guardrail_ai_attempts (run_id)
where
    run_id is not null;

alter table care.guardrail_ai_attempts enable row level security;

revoke all on care.guardrail_ai_attempts
from
    public,
    anon,
    authenticated;

do $$ begin
 if not exists(select 1 from pg_policies where schemaname='care' and tablename='guardrail_ai_attempts' and policyname='private_api_only') then
 create policy private_api_only on care.guardrail_ai_attempts to care_api using(true) with check(true);
 end if;
end $$;

grant
select
,
    insert,
update on care.guardrail_ai_attempts to care_api;
