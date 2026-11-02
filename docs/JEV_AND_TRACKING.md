# Mia Jev and request tracking

This implements the user-authorized synthetic Jev experiment. It does not establish clinical validation or enable real-patient triage. Clinical approval remains false.

## Flow

Mia uses a bounded local LangGraph: safety checks → TypeSafe Jev decisions when enabled → strict output/policy validation → clarification questions → public directory/live slots → review. Confirmation remains a separate bearer-protected, idempotent booking request. Deterministic urgent concerns override model decisions and remove booking cards. Uncertain, unsupported, complex or failed classifications hand off rather than produce routine doctor options.

The actual model is **`typesafe/jev-1.14`**, called through the local LiteLLM **`/v1/systemone`** route and OpenRouter. This is TypeSafe's native typed decision protocol, not a general chat model with a JSON prompt. One request asks content policy, urgency, information sufficiency and directory scope. Mia does not make a separate Llama Guard call. The reusable standalone prescription content check uses the same Jev decision question. Administrative card clicks do not call the model again. The `MIA_AI_ENABLED` flag controls the combined Mia call; `GUARDRAIL_AI_ENABLED` controls standalone prescription content checks. Scope is limited to General Medicine, Allergy and immunology, Endocrinology and Cardiology. Existing-condition specialist filters require an explicit follow-up statement; nonspecific symptoms do not establish a disease.

Jev probabilities are model scores, not validated medical danger probabilities. Admission/abstention thresholds are conservative engineering settings for the synthetic demo and require clinician-reviewed evaluation before real use. The question screen is still mandatory for routine candidates.

### Clarification and decision reasons

The native questions distinguish identifying a symptom from deciding whether waiting is safe. Sneezing with an itchy nose can identify a nasal-symptom candidate without an established allergy, seasonal history or duration; no allergy diagnosis is inferred. Accepted candidates still complete the mandatory safety/adult/complex-context screen before directory options.

Validation preserves the model's urgency/scope labels instead of replacing every abstention with `insufficient / unsupported`. `assessment.reason_code` and the metadata-only `ai.response_validation` span explain the failed policy check. Information, routine-confidence and scope-confidence uncertainty produce `clarify`, asking the user to restate symptoms, duration and severity together. They produce no screening token, doctor cards or emergency banner. Explicit unsupported scope, concerning urgency, missing specialist evidence and provider/accounting failure still hand off; emergency signals retain priority. Thresholds have not been lowered. No automatic retries or deterministic fallback to doctor options are introduced.

| Reason | Outcome |
|---|---|
| `MIA_MORE_INFORMATION_REQUIRED` | Ask for a fuller symptom description |
| `MIA_INFORMATION_CONFIDENCE_LOW` | Ask for clarification |
| `MIA_ROUTINE_CONFIDENCE_LOW` | Ask for clarification |
| `MIA_SCOPE_CONFIDENCE_LOW` | Ask for clarification without choosing a specialty |
| `MIA_SCOPE_UNSUPPORTED` / `MIA_SPECIALIST_EVIDENCE_MISSING` | Clinician handoff |
| `MIA_URGENCY_UNCERTAIN` / `MIA_PROMPT_ASSESSMENT_SIGNAL` | Clinician handoff |
| `MIA_EMERGENCY_SIGNAL` | Emergency response |

Each newly submitted free-text clarification may make one budgeted Jev call; fixed card controls do not. Responses contain validated model labels plus the policy reason, not raw probabilities or text. The database attempt ledger continues to retain labels; the detailed reason is in the response and correlated Jaeger validation span.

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

Current evidence is linked from [the patient flow verification report](VERIFICATION.md#patient-flow-completion-and-combined-jev--2-november-2026): 198 focused tests, full/fresh-stack acceptance, combined native decision/accounting checks and prescription browser journeys passed. Those regression checks use no paid inference.

One separately authorized live call used the fictional statement “Runny nose, headache”. Jev returned `insufficient` urgency, `unsupported` scope and `appropriate` content. The response was a non-emergency handoff (`call112: false`), with one Mia model attempt and zero separate guardrail attempts. The ledger recorded 1,410 input tokens, 219 output tokens and $0.000059220 actual cost; its Jaeger trace contains 13 spans. See [safe operational evidence](jev-live-check.json). This verifies connectivity and accounting for one call, not clinical quality or reliable routing of common symptoms. Broader clinician-reviewed evaluation remains outstanding; no paid retry was made.

## LiteLLM dashboard

Open **http://127.0.0.1:4000/ui**. This is separate from the patient/doctor login. Display the generated operator credentials privately:

```sh
docker compose --env-file docker/compose.defaults run --rm accounts dashboard
```

Do not paste that output into chat or tickets. The generated UI password differs from the internal proxy key. The dashboard uses a separate database/role with no access to clinical/Auth schemas. Models are configured by the checked-in gateway config; raw prompt/response and spend-content logging remains disabled. Use the application cost ledgers and Jaeger for authoritative workflow diagnostics. The environment-admin login is appropriate only for this machine-local demo; provision individual administrators before sharing a deployment.

## Why a response says `model_called: false`

Editing `.env` does not update running containers. Open **http://localhost:3000/api/v1/health** to inspect non-secret inference flags. Normal `--env-file docker/compose.defaults` startup deliberately disables inference; the explicit private-file command above is required to load your key/flags. Model-free administrative controls and local policy/emergency checks may also legitimately skip inference. A clinician-review handoff is not an emergency classification and no longer emits an emergency card.

In the browser Network panel, copy the response `X-Trace-ID` and `X-OTel-Trace-ID`. The latter opens directly at `http://127.0.0.1:16686/trace/TRACE_ID`. Requests are correlated without storing symptom text. For recent Mia decisions, use the README operator SQL terminal:

```sql
select r.created_at, r.request_id, r.otel_trace_id, r.workflow_id,
       r.status_code, coalesce(a.outcome, 'no_model_call') as outcome,
       a.model, a.decision_urgency, a.decision_scope, a.content_safety,
       a.status as cost_status, a.actual_usd, a.reserved_usd
from care.request_events r
left join care.mia_ai_attempts a on a.request_id = r.request_id::text
where r.route = '/api/v1/mia/message'
order by r.created_at desc
limit 30;
```

Pending cost remains unknown, with its reservation retained. Raw symptom/request text is intentionally absent from console logs, trace events and ledgers. Source/clinical records stay private under their existing access controls.

The default acceptance runner now checks inference flags first and stops before model calls when live inference is enabled. Use `python3 docker/verify_fresh.py` for an isolated no-key acceptance stack while keeping the main app live. This prevents a regression suite from silently consuming your provider budget.

## API tracking payload

The shared browser API client generates a fresh `crypto.randomUUID()` turn ID before each request. Every JSON-object request contains `tracking_id` with that ID, matching `X-Turn-ID`; GET and binary upload requests use the correlation headers. The API independently generates a `uuid.uuid4()` request ID on every request, including errors. `X-Tracking-ID` and the existing `X-Trace-ID` contain that authoritative server ID; `X-OTel-Trace-ID` is the distributed trace reference.

```json
{
  "message": "Pune",
  "tracking_id": "<UUID generated by the application>"
}
```

The transport middleware validates the UUID and rejects a body/header mismatch with `INVALID_TRACKING_ID`. It removes the reserved field before strict domain validation, so tracking metadata never enters model state, prompts or clinical records. Existing clients without the field remain supported. JSON transport bodies are bounded to 2 MiB; binary/audio limits remain separate. IDs grant no authentication, ownership, role or booking rights. The server never adopts a model-supplied or client-supplied ID as its authoritative request ID.

Tracking is transport/server metadata only. There is no request-tracking panel, browser request-history store or role-facing tracking UI. Inspect request payloads/response headers in the browser Network panel, PostgreSQL metadata or Jaeger. The shared care API is covered; third-party Auth internals, Next.js assets and separately signed storage transfers use their own mechanisms.

The dashboard starts with the normal Compose stack. If only LiteLLM needs starting and you use private OpenRouter settings:

```sh
docker compose --env-file docker/compose.defaults --env-file .env up -d --wait litellm
```

Open **http://127.0.0.1:4000/ui**, then display its separate generated login privately with:

```sh
docker compose --env-file docker/compose.defaults run --rm accounts dashboard
```

Use Jaeger and the application PostgreSQL ledgers for request-level traces and costs; raw prompt/response logging remains disabled in LiteLLM.
