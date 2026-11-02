# Mia Jev and request tracking

This implements the user-authorized synthetic Jev experiment. It does not establish clinical validation or enable real-patient triage. Clinical approval remains false.

## Flow

Mia uses a bounded local LangGraph: safety checks → TypeSafe Jev decisions when enabled → strict output/policy validation → clarification questions → public directory/live slots → review. Confirmation remains a separate bearer-protected, idempotent booking request. Deterministic urgent concerns override model decisions and remove booking cards. Uncertain, unsupported, complex or failed classifications hand off rather than produce routine doctor options.

The actual model is **`typesafe/jev-1.14`**, called through the local LiteLLM **`/v1/systemone`** route and OpenRouter. This is TypeSafe's native typed decision protocol, not a general chat model with a JSON prompt. One request asks urgency, information sufficiency and directory scope. Administrative card clicks do not call the model again. Scope is limited to General Medicine, Allergy and immunology, Endocrinology and Cardiology. Existing-condition specialist filters require an explicit follow-up statement; nonspecific symptoms do not establish a disease.

Jev probabilities are model scores, not validated medical danger probabilities. Admission/abstention thresholds are conservative engineering settings for the synthetic demo and require clinician-reviewed evaluation before real use. The question screen is still mandatory for routine candidates.

References: [OpenRouter Jev guide](https://openrouter.ai/docs/guides/community/jev), [Jev model and pricing](https://openrouter.ai/typesafe/jev-1.14), [LiteLLM native decision routes](https://docs.litellm.ai/docs/decisions). Pricing was checked on 2 November 2026: $0.042 per million input tokens, $0 output. Actual provider charges and missing usage are tracked separately from admission reservations.

## Enable Jev

The safe configuration contract is `.env.example`. In your private root `.env`, add/update these values yourself:

```dotenv
OPENROUTER_API_KEY=YOUR_PRIVATE_OPENROUTER_KEY
MIA_AI_ENABLED=true
MIA_CLASSIFICATION_MODEL=typesafe/jev-1.14
MIA_DAILY_BUDGET_USD=0.50
MIA_MAX_ATTEMPT_USD=0.005
MIA_MAX_REQUESTS_PER_MINUTE=20
```

Then run privately:

```sh
docker compose --env-file docker/compose.defaults --env-file .env up --build --force-recreate -d --wait
```

The normal README command uses no private file, keeps inference off and supports the labelled deterministic demo. Enabling Mia does not enable consultation inference. If enabled inference cannot complete, Mia fails closed; it does not secretly substitute deterministic routine routing. Provider keys are supplied only to LiteLLM. API/worker use a generated internal proxy credential from the existing private runtime volume. Agents do not inspect private files or generated credentials.

## Tracking and privacy

Every API response carries:

| Header | Meaning |
|---|---|
| `X-Trace-ID` | Server-generated UUID request/support reference |
| `X-OTel-Trace-ID` | Actual OpenTelemetry trace ID, distinct from the request UUID |
| `X-Workflow-ID` | Opaque correlation UUID linking a Mia flow and its booking confirmation |
| `X-Turn-ID` | Opaque UUID for the individual HTTP attempt |
| `X-Tracking-Persisted` | Whether the request metadata was saved to PostgreSQL |

Correlation IDs grant no role, patient scope or booking authorization. Mia preserves workflow correlation through card choices, sign-in resume and confirmation; each attempt gets a fresh turn ID. Booking retries retain the existing idempotency key.

Application and worker spans use an explicit metadata allowlist. The local OTel Collector filters attributes and strips events/status descriptions before forwarding to Jaeger. Prompt, response, symptom, transcript, record text, patient identifiers, authorization headers and cookies are excluded. LangSmith/content tracing is disabled for the bounded graphs. LiteLLM message logging, source span events and public proxy access are disabled; proxy stdout/stderr are suppressed because upstream error messages may contain content.

Open **http://127.0.0.1:16686** for the local Jaeger viewer. Search by the `X-OTel-Trace-ID`, or filter application spans by `request.id` / `workflow.id`. The existing short error reference comes from the server request UUID. Jaeger traces are operational diagnostics; PostgreSQL audits and admission/cost ledgers remain authoritative. Telemetry failure does not block direct booking; paid inference is blocked when accounting cannot safely admit it.

## Inspect metadata

Use the operator SQL terminal documented in README. These queries contain no credentials or clinical content:

```sql
select request_id, workflow_id, turn_id, otel_trace_id, method, route,
       status_code, duration_ms, created_at
from care.request_events
order by created_at desc
limit 50;

select id as attempt_id, model, status, outcome, model_called,
       reserved_usd, actual_usd, input_tokens, output_tokens,
       request_id, otel_trace_id, run_id, turn_id, created_at
from care.mia_ai_attempts
order by created_at desc
limit 50;
```

A pending attempt with unknown actual cost retains its reservation; it is not treated as free. No raw questions or output are stored in either metadata table. Public browser database roles have no access to these tables. Existing consultation attempt records retain their consultation/actor boundaries and now include correlation metadata as well.

## Verification

Verification evidence is linked from [the verification report](VERIFICATION.md#typesafe-jev-litellm-and-trace-tracking--2-november-2026): 121 focused tests, full/fresh-stack acceptance, native mocked-provider accounting, actual proxy trace/privacy checks and browser correlation checks passed. Tests use fictional statements, mocked provider responses and no paid inference. Live Jev quality, OpenRouter account/provider availability and end-to-end billing require a separately enabled, human-funded evaluation; passing software tests does not certify clinical routing.
