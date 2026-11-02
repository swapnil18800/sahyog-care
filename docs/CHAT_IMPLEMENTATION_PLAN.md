## Confirmed decisions

- One warm conversational workspace at the top of Patient Overview; retain direct booking and the next-appointment/preparation components.
- Exactly the four active conditions already in the current application. Support ambiguity and out-of-scope concerns without forcing a diagnosis.
- LangGraph for a bounded stateful workflow; shared backend tools and explicit booking confirmation.
- One app-wide AI configuration with independently switchable models and access paths for every feature/task: conversation, prescription reasoning, classification and profanity/toxicity checks.
- LiteLLM Proxy and the OpenTelemetry Collector run as local Docker services in the existing Compose project. Reuse existing PostgreSQL, worker and private storage; no hosted application platform is required.
- OpenRouter and direct providers are selectable upstream connections behind LiteLLM. Provider keys stay server-side and will be supplied later. No-key local startup must remain supported.
- Reusable guardrails, private bounded memory, metadata-only observability and durable per-request/per-attempt cost accounting.
- Future prescription extraction, medication reconciliation and custom MCP reuse the same gateway, context services, tools and controls.

All file paths, environment variables, configuration samples, services and interfaces below are implementation targets, not claims that they have been created.

## Product boundary

Place one conversational workspace at the top of Overview, using the current mint/white theme. Keep direct booking and the next-appointment card available underneath. Guests may describe a concern and browse public profiles; saving private preparation or booking requires patient sign-in. Front desk retains its separate appointment-only experience.

The active four conditions are type 2 diabetes, essential hypertension, primary hypothyroidism and seasonal allergic rhinitis. Earlier must-have documents selected abdominal pain, headache, back pain and joint pain as symptom groups; that historical routing policy is unapproved and must not be silently reused for these four conditions.

The experience helps a person find an appropriate care professional. It must not diagnose a disease from symptoms, imply a diagnosis, rank doctors by invented quality, or recommend medicines/doses. Ambiguous, unrelated and concerning presentations are valid outcomes, not failures to force into one of four buckets. Known-condition follow-up and an undiagnosed symptom are different intents.

Example tone: “Thank you for sharing that. I can help you find someone to talk to. Could you tell me a little more about what you’ve noticed?” After a clinically approved route is available: “Based on what you’ve shared, these clinicians may be a helpful next step. You can choose a time that feels right.” Use warmth without false reassurance, diagnoses or promises that someone is monitoring the chat.

## Local Docker deployment requirement

Reuse the existing local `compose.yaml`, `Dockerfile`, FastAPI API, independent worker, PostgreSQL database, private upload storage, Auth and Next.js web. Docker is the required deployment target. The implementation must extend this setup, preserve current data/accounts and keep the normal one-command startup healthy with no external model key, hosted database, LangGraph cloud, managed worker or host-installed Python/Node.

Required additional local services, to be implemented later:

| Service | Responsibility | Exposure |
|---|---|---|
| `litellm` | Shared model gateway, registered aliases, provider connections, callbacks and gateway controls | Private Docker network; no browser-held gateway/provider key |
| `otel-collector` | Receive, filter, batch and export metadata-only traces | Internal OTLP endpoints; no public ingestion required |
| Local trace backend | Store/query traces; Jaeger is the initial lightweight choice | Optional localhost-only viewer |

LangGraph and domain context/tool adapters remain in the API/worker. API/worker call the local LiteLLM Proxy; they do not integrate separately with every external provider. Memory, the application cost ledger and reconciliation reuse PostgreSQL with scoped migrations/grants. If LiteLLM's database-backed virtual keys/spend controls are used, provision its own database/schema and restricted role in the existing Postgres container; do not share the application's runtime role or clinical tables. The application accounting ledger remains authoritative for pre-call admission and complete turn-level totals.

The proposed canonical `config/ai.yaml` must be the source for app task routes and model deployments. A loader can derive LiteLLM's native configuration from it; that derived file must not become a second manually edited source of model settings. Package only non-secret configuration into images. Pin tested dependency/image versions at implementation time rather than floating tags.

During implementation, add blank `OPENROUTER_API_KEY` and optional direct-provider placeholders to `.env.example`. Provider keys are injected only into the LiteLLM service; API/worker receive a scoped internal gateway credential. Generate local internal secrets into private persistent volumes without printing them. No actual `.env` file is created, read or changed by agents. Document explicit optional env-file loading because the current default command selects `docker/compose.defaults` and does not automatically read the root `.env`. The following is the intended future operator command once that wiring exists and the human has created their private file:

```sh
docker compose --env-file docker/compose.defaults --env-file .env up --build -d --wait
```

No-key mode must register no billable routes, make no provider health-test calls and report live inference as disabled. A supplied key must not by itself enable inference or symptom routing: task activation, valid pricing/accounting, provider/privacy capability validation and the relevant clinical gates are independent requirements. OpenRouter/direct inference needs external connectivity; the app, state, gateway and telemetry remain locally hosted. This does not claim offline local-model inference.

Keep telemetry queues bounded and exporter failures non-blocking for ordinary application workflows. Proxy inference failure must offer an understandable fallback while direct booking remains available. Future MCP can run as an optional local Compose service over the same narrow service/tool layer. Health checks must inspect local process/dependency readiness and must not trigger paid inference.

Exit evidence: fresh no-key startup; all required services healthy; update/restart preservation; secret injection/isolation tested with non-secret sentinels; no credentials in build layers/frontend/logs; current full acceptance remains passing; metadata-only trace delivery and collector-outage behavior. Live provider tests are separate until a human supplies keys and the evaluated gateway/task implementation exists.

## Architecture decision

Use a small LangGraph workflow, one application AI gateway, a locally hosted LiteLLM Proxy, selectable OpenRouter/direct upstream providers, and existing PostgreSQL for durable state and usage accounting. The OTel Collector and trace backend are also local Docker services. No vector database, training pipeline, autonomous multi-agent loop or hosted orchestration platform is required.

```text
Overview chat + fixed approved UI components
  -> FastAPI: identity, thread ownership, quotas and streaming
  -> reusable input/safety policy
  -> bounded LangGraph workflow
  -> application AI gateway: task configuration, context validation, cost reservation
  -> local LiteLLM Proxy -> OpenRouter OR approved direct provider
  -> validated intent/evidence + clinician-approved care-navigation policy
  -> shared directory / scheduling / booking / handoff services
  -> schema-validated UI events

Application + LiteLLM metadata -> local OTel Collector -> local trace backend
```

LangGraph coordinates state and branches; it does not own clinical approval, authentication or booking correctness. Use the library inside the existing API, with a database checkpointer; a hosted LangGraph service is unnecessary.

Graph stages:

1. Verify session ownership and bind the server-resolved actor/patient scope. Guest identity is nonprivileged; a thread ID alone never authorizes access.
2. Apply length/encoding/rate limits and inspect the original current message and unresolved safety context before inference. Recognized concern, unavailable safety assessment or uncertainty goes to a reviewed handoff path. A keyword screen alone cannot certify the absence of risk.
3. Extract intent, user-reported facts and supporting text spans into a strict schema. Treat prompts, chat content and uploaded text as untrusted data. Ask a bounded clarification when necessary; do not force a condition label.
4. Consult a versioned, clinician-approved care-navigation policy. Until approval and natural-language evaluation are complete, symptom-derived routine routes and recommended doctor cards remain disabled. The existing human-handoff behavior and independent public directory remain available.
5. Query real active clinicians and future slots using existing services. Return up to three choices for an approved route. Never let the model invent names, IDs, credentials, prices or availability.
6. Validate the full response, then render allowlisted UI components. On errors, unsupported scope, budget exhaustion or timeout, show an understandable recovery/handoff path and retain direct booking.
7. Pause for explicit patient selection and confirmation before calling booking. Preserve the current ownership, stale-slot, unique-claim and idempotency rules. Graph resume/retry must never repeat an unconfirmed write.

## Generative UI contract

Generate structured state and empathetic text, not executable HTML/JavaScript or unrestricted tool invocations. The server emits typed events such as `assistant_message`, `clarification`, `doctor_choices`, `slot_choices`, `booking_review`, `booking_confirmed` and `handoff`. React maps these to existing cards, buttons, date/slot selectors and confirmation UI.

A `doctor_choices` event contains actual directory/slot objects populated by services, a server-validated route reference, policy version and request ID. The client renders at most three cards. Model-produced doctor IDs are never used as an authority. Disable old slot actions when state changes, and revalidate on confirmation. Never stream unvalidated medical advice or partial JSON into interactive cards. Validated warm text may stream; safety and action payloads are buffered until complete.

## One model configuration point

Proposed authoritative file: `config/ai.yaml`, loaded through a typed settings module. It defines mode, model aliases, approved provider endpoints, required capabilities, temperature, context/output limits, timeouts, retry/fallback limits, and token/cost policies. Prompts and clinical content are separately versioned assets, not alternative provider configuration locations.

`api/app/ai/gateway.py` is the single feature-facing inference interface. It resolves a named task to a registered local proxy route, validates context/contracts, reserves cost and calls the local LiteLLM server. Graph nodes and domain features never call provider SDKs or OpenRouter directly. A repository check enforces this boundary. Configure an evaluated primary and at most one evaluated fallback per task; capability, privacy and budget checks cannot be relaxed during fallback.

`OPENROUTER_API_KEY` is a server-side secret reference, never a value in YAML, the browser, reports or prompts. A real OpenRouter key is needed for live calls even when the app runs locally. Docker must still start without one: default to an explicitly labeled, non-inference fixture/handoff mode, and fail closed if live mode is enabled without valid configuration. A human supplies the key through the existing trusted secret-settings workflow; agents do not read secret files.

Pin an explicit model/endpoint after an evaluation bake-off rather than using automatic “cheapest” routing. Require structured-output capability and verified forwarding of OpenRouter provider constraints. Proposed provider policy: approved endpoints only, `require_parameters=true`, `data_collection=deny`, and ZDR enforcement where supported. Verify effective routing, response endpoint, retention constraints and behavior through an integration test; do not merely assume the SDK forwarded options. No fallback may silently change privacy, region, model capability or cost ceilings. External provider processing remains an explicit managed-service boundary, even on a local app.

## Shared AI platform and feature profiles

The LLM integration is an application-wide module, not part of the chatbot component. Each feature invokes a registered task through the same gateway. `config/ai.yaml` remains the single source for task-to-model aliases, capabilities, context/output limits, attempt limits, privacy requirements, feature flags and budgets. Tasks cannot exceed installation-wide ceilings. The evaluated primary/fallback pair is configured per task; one model need not serve every task.

Initial task registry:

| Task | Context builder / output contract | Activation boundary |
|---|---|---|
| `care_navigation` | Current thread, user-reported facts and approved policy -> clarify/handoff/approved route intent | Current chat plan; routine routing needs clinical approval |
| `prescription_extraction` | Explicitly selected owned document/pages -> source-linked medicine fields and unresolved fields | Future measured OCR/vision/extraction integration; current fixture intake remains unchanged |
| `medication_reconciliation` | Authorized history, extracted prior prescription, patient-confirmed current use and proposed clinician plan -> clinician-only discrepancies and missing information | Future evaluated assistance; no automatic treatment instructions or publication |

Feature packages own versioned prompts, context builders, Pydantic request/response schemas, service adapters and evaluation cases. They call `ai.run(task=..., context=...)`, without importing provider SDKs or configuring models. The application gateway owns task/context validation and durable budget admission; the local LiteLLM Proxy owns provider transport, configured routing and callbacks. Retry ownership is explicit so application, proxy and provider retries cannot multiply invisibly. All attempts flow back into the same ledger and metadata logging. Shared guardrails run with a task-specific policy: conversational profanity handling must never silently censor or rewrite prescription evidence. Central controls are reused without requiring identical prompts, memory or policies across all features.

Suggested separation:

```text
config/ai.yaml
api/app/ai/                 # settings, gateway, budgets, telemetry, shared guardrails
api/app/features/
  care_navigation/          # workflow, context, prompts, schemas, evaluations
  prescription_extraction/  # future source-grounded extraction task
  medication_reconciliation/# future clinician review task
api/app/services/           # existing auth, records, booking, scribe and preparation rules
api/app/tools/              # shared narrow registry for HTTP, graph and future MCP
```

Adding a feature means registering its task profile, implementing its context builder/schema and domain adapter, and passing its evaluation and authorization tests. It does not require another OpenRouter integration, logging implementation, credential store or budget mechanism. Initially register future task contracts disabled; do not advertise working OCR or reconciliation inference before implementation and measured verification.

### Feature-level model switching and access paths

Each feature can independently choose models for each internal task: conversation generation, classification, moderation, extraction and clinician-only medication reasoning. “One configuration point” does not mean one global model. In particular, `symptom_booking.generation` may use a GPT deployment, `prescription_review.reasoning` a Haiku deployment, and classification/moderation tasks a Jev deployment. These are example assignments pending evaluations, not claims about selected exact models or measured quality.

Keep three layers in the same authoritative configuration:

1. Connections: direct OpenAI/Anthropic/TypeSafe upstream access or OpenRouter, all behind the required local LiteLLM Proxy. References contain server-side secret names and approved endpoint/privacy settings, never key values.
2. Deployments: stable application aliases resolving to an exact provider model ID/version, supported operation, capabilities, price/accounting policy and compatible fallback. The same model can have separate direct and OpenRouter deployments.
3. Feature/task routes: assign each task to a deployment with task-specific limits, prompts/schema versions, moderation policy and evaluation/clinical approval state. Shared defaults can be overridden within global ceilings.

Illustrative application-owned YAML, not directly executable LiteLLM Proxy configuration:

```yaml
connections:
  openai_direct: {transport: direct, provider: openai, secret_ref: OPENAI_API_KEY}
  anthropic_direct: {transport: direct, provider: anthropic, secret_ref: ANTHROPIC_API_KEY}
  typesafe_direct: {transport: direct, provider: typesafe, secret_ref: TYPESAFE_API_KEY}
  openrouter: {transport: openrouter, secret_ref: OPENROUTER_API_KEY}

deployments:
  conversation_gpt:
    connection: openai_direct
    model: "<pinned-gpt-model-id>"
    operation: generate
  prescription_haiku:
    connection: openrouter
    model: "anthropic/<pinned-haiku-model-id>"
    operation: generate
  classifier_jev:
    connection: typesafe_direct
    model: "<pinned-jev-model-id>"
    operation: decide

features:
  symptom_booking:
    generation: {deployment: conversation_gpt}
    classification: {deployment: classifier_jev}
    moderation: {deployment: classifier_jev}
  prescription_review:
    reasoning: {deployment: prescription_haiku}
    moderation: {deployment: classifier_jev}
  medication_reconciliation:
    reasoning: {deployment: prescription_haiku}
```

Examples: changing `prescription_review.reasoning.deployment` changes that task alone. Defining an Anthropic-direct Haiku deployment lets the same feature switch from OpenRouter to Anthropic without changing its prompt, UI or service adapter. Switching `symptom_booking.generation` between evaluated GPT/Claude deployments is equally possible when the output schema and required capabilities match. A shared deployment intentionally affects all references; create separate deployment aliases when independent changes are desired. Moderation and classification may reuse the same model while retaining different rubrics, thresholds and task budgets.

Both access paths use the same local server: application -> application AI gateway -> LiteLLM Proxy -> direct provider, or application -> application AI gateway -> LiteLLM Proxy -> OpenRouter -> provider. OpenRouter is an upstream access path. Feature code and LangGraph do not bypass the local proxy when switching providers.

Expose typed `generate` and `decide` operations inside the gateway, with a common metadata/usage envelope. Jev is a decision model and must use a tested LiteLLM Decisions/System One integration; it is not a drop-in chat-completion model. Verify the exact LiteLLM Proxy release, decision endpoints and provider support, including cost and usage semantics, before pinning dependencies. Decision requests have their own request schema and failure/uncertainty handling. Switching between a chat classifier and a decision model requires a registered adapter that preserves the task's typed result contract; changing an arbitrary model string must never silently change semantics.

Jev is an evaluated candidate for intent classification and context-aware profanity/toxicity checks. Do not claim clinical safety, calibrated local thresholds or multilingual profanity accuracy from its typed response shape. Test obscured words, medical anatomy, quotation, negation, distress and Hindi-English examples. Distinguish profanity from toxicity and medical urgency; a profanity label alone cannot block a person from accessing care. All classifier attempts count toward shared usage/cost limits. A clinical routing gate cannot be disabled by swapping the classifier.

Configuration changes are operator-only and versioned. Validate credentials by reference, provider availability, capabilities, output contracts, fallback compatibility, pricing and privacy constraints before activation. Pin a configuration snapshot per in-flight turn; when changing a conversation/clinical policy across turns, explicitly migrate or restart incompatible state and revalidate any outstanding route/proposal. A model-only change can preserve canonical user context, but old routing decisions are not grandfathered into a different clinical policy. Log configuration version and resolved task/deployment/model/provider as metadata. Support a restart-based validated activation first; hot reload or an operator settings UI can be added later using the same validation, atomic activation and rollback path. “Switch whenever needed” means an evaluated, validated configuration change, not arbitrary browser-supplied model IDs.

### Doctor context and medication history

Persistent patient history belongs in authorized, source-backed records, separate from short-lived chat memory. A reusable patient-context service retrieves only relevant permitted records for the requested purpose and assigned encounter. It must preserve distinct evidence categories: documented historical prescription, patient-reported current use, explicitly confirmed current use, and the doctor's new proposed plan. A past prescription is not proof that a medicine is still taken, that a course was completed, or that it should be stopped.

Context includes source document/page/date, medicine identity and recorded fields, verification/uncertainty state, and source-linked missing/conflicting information. Unknown allergy, duration or adherence information remains unknown; an empty field never means a negative finding. Normalize only through an approved medicine vocabulary with ambiguity preserved. Keep the source evidence available for the doctor and distinguish reported facts from model suggestions.

The clinician view can show “Previously recorded”, “Patient says they currently take”, “New proposed plan” and “Needs clarification”. The assistant highlights discrepancies and prompts review; the doctor resolves them. Existing clinical approval, real-signature and patient-publication gates continue to control any Start/Continue/Changed/Stop instructions. No automatic substitutions, discontinuation or treatment decisions arise from adding an AI task. Neither chat nor MCP may fetch an entire medical history without operation-specific authorization, and raw history is never automatically placed in every model prompt.

## Observability: OpenTelemetry foundation

This section specifies future instrumentation. The existing app currently has request IDs and metadata-only audit entries; this planning document does not install OTel or add services.

Reuse LiteLLM Proxy callbacks for model-call metadata, plus explicit application spans for workflow, memory, safety and tool operations. Export through the required local OTel Collector to one local trace backend (initially Jaeger). Standard OpenTelemetry APIs and OTLP keep this portable. Defer a larger Prometheus/Grafana/log-storage stack until needed. Structured JSON service logs remain correlated with trace/span/request IDs. No hosted observability account is required.

Instrument FastAPI requests and outgoing HTTP calls, explicit LangGraph nodes, the shared LLM gateway, guardrail decisions, tool services, booking and worker jobs. Carry W3C trace context across server boundaries; correlate background work and resumed graph turns with span links plus opaque run/turn IDs. A resumed conversation starts a new request trace, rather than one indefinitely open span. Do not place patient IDs or chat content in propagated baggage. Map the existing user-visible request ID to the trace ID; do not silently treat the current UUID request ID as an existing OTel trace.

Trace shape: chat request -> ownership/quota -> safety policy -> graph node -> gateway admission -> each provider attempt -> schema/policy validation -> directory/slots -> UI event. Booking confirmation is a separate attributable request, linked to the proposal/turn; the booking service still owns idempotency. Record retries, fallback, timeout, cancellation and budget rejection as distinct metadata outcomes. Assign one instrumentation owner to each provider attempt to avoid duplicate LiteLLM and HTTP/graph spans and double-counted usage. Use the pinned Proxy release's tested OTel integration and explicitly verify propagation from application spans into Proxy/provider attempts. Avoid duplicate model spans and duplicate usage accounting when combining proxy callbacks with application instrumentation.

Measure request/node/model/tool latency, time to first validated visible text, input/output/billable usage, estimated/actual cost, model attempts, schema failures, guardrail reason codes, handoff/clarification counts, rate/budget rejection, booking conflict rate and worker queue age. Provider TTFT and time to first validated UI output are different measurements. Use low-cardinality metric labels such as task/model/outcome; do not use user/thread/request IDs, raw exception messages or symptom text as metric labels. Use GenAI semantic conventions where supported and pin the conventions/instrumentation versions.

Capture content is off by default at the source: no prompts, completions, symptoms, notes, prescriptions, tool argument payloads, authorization headers, cookies, SQL parameters, exception bodies or checkpoints in exported telemetry. Prefer an attribute allowlist and explicitly sanitize errors; Collector filtering is defense in depth, not the primary privacy boundary. Thread/run IDs are opaque, access-controlled trace correlation fields, never metric labels. Disable automatic LangSmith/content tracing and default third-party callbacks unless explicitly reviewed. LangGraph state storage remains private operational memory, separate from telemetry.

Telemetry may be sampled, dropped or temporarily unavailable. It must never be the authority for clinical approval, authorization, spend enforcement or immutable audit. The PostgreSQL budget ledger and metadata audit stay authoritative. Use bounded telemetry queues and graceful exporter failure, while failing paid-call admission closed when budget accounting is unavailable. Capture all local test traces initially; define production sampling/retention separately. Verify an unhealthy collector cannot break direct booking or create an unmetered model call.

Acceptance: one correlated turn across graph/provider/tool boundaries; distinct fallback attempt; worker/resume correlation; latency/token/cost dashboards; reason-coded budget/guardrail failures; no raw-content or secret fields in captured success/failure traces; bounded low-cardinality metrics; and a collector-outage test. Observability belongs in foundation slice 1 and extends through every later slice, including future MCP transport.

## Memory and privacy

**Implemented exception, 2 November 2026:** the user authorized opt-in seven-day memory for the doctor day assistant and patient prescription chat. See [the implemented scope and retention contract](CHAT_MEMORY.md). Their private bounded PostgreSQL conversations, topic episodes and explicit text-size preference do not implement a longitudinal health profile or change Mia's care-navigation retention proposal below.

Use three distinct stores of information:

- Conversation state: recent turns, asked questions, selected language, user-reported facts with source-turn references, unresolved safety concerns, route-policy decision and selected appointment proposal. PostgreSQL-backed LangGraph checkpoints support reload/restart. Proposed default: a 24-hour thread lifetime, visible reset/delete controls and no cross-session health profile.
- Durable operational truth: existing patient identity, confirmed appointments and records stay in their current services. Re-fetch them when needed. A model summary is never a source of truth for a diagnosis, prescription, consent or appointment.
- Optional preferences: only explicitly opted-in preferences, such as language, may be remembered across conversations. Long-term health memory is out of scope for this slice.

Before saving a guest chat or forwarding it externally, explain the synthetic-only scope, processor use and retention in the flow. Keep anonymous state short lived and bound to an opaque server-managed session; on sign-in, validate ownership before transferring the thread to the verified account. Never accept browser-supplied actor/patient IDs as authority. Revalidate every thread request and tool invocation; privately scope checkpoints and attachment references. No raw notes, symptom text, transcripts or prompts in general logs, analytics, shared prompt caches or cross-user memory.

Context building includes recent turns plus compact structured state. Preserve current raw input and unresolved safety evidence outside lossy summaries; do not silently drop a prior concern when trimming. Expiry/delete must remove the thread, checkpoint snapshots, checkpoint writes/blobs, summaries and caches. Retain only necessary metadata-only audit and cost records. Local conversation persistence does not imply that external providers retain nothing.

## Tokens, cost and execution limits

Starting values for the care-navigation task, not measured performance guarantees. Future extraction/reconciliation task profiles have separate evaluated limits within shared installation ceilings:

| Control | Proposed initial value |
|---|---|
| User message | 2,000 characters maximum |
| Input context per model call | 6,000 tokens, including prompts, tools and schema |
| Output per call | 512 tokens, with provider-supported total/reasoning limits verified |
| Model attempts per task | At most two, including repairs, retries and fallback |
| Total model attempts per user turn | At most five across moderation, classification, generation and every retry; all count toward the same turn budget |
| Clarification prompts | At most three before reviewed handoff/recovery |
| Thread | At most 20 user turns or 16,000 cumulative provider tokens, whichever comes first |
| User concurrency | One active turn per thread; bounded account/IP concurrency |
| Chat rate | Six turns/minute/account, with stricter anonymous/IP controls |
| Call timeout | 15 seconds per attempt; bounded end-to-end deadline |
| Spend | Explicit per-thread, per-actor/day and installation/day ceilings required for live mode |

Use the configured model tokenizer conservatively and reserve output capacity; do not confuse characters with tokens. Enforce admission before every paid attempt with an atomic PostgreSQL cost/token reservation. Track request/turn IDs, model/provider, prompt/config version, usage, latency, outcome and estimated/actual cost without content. Reconcile actual provider usage, including billable reasoning/cached usage according to the endpoint contract. Unknown prices, missing accounting storage or exhausted budgets deny paid calls. Timeouts/client disconnects may still incur charges: keep reservations until reconciliation, rather than releasing them immediately. Never duplicate paid calls on graph replay without a request-state check.

LiteLLM Proxy supplies routing/logging and optional database-backed budgets, but the application's durable reservation ledger remains the spending authority across features and attempts. Configure the Proxy's database if relying on its budget controls; verify they do not fail open or conflict with application reservations.

### Required cost record for every request

Per-request cost visibility is mandatory across every feature, including background AI work and future MCP calls. Keep an application-request/turn record and a child record for every billable inference attempt. Generation, classification, profanity/toxicity checks, OCR/vision services, context summarization, retries and fallbacks are distinct attributable charges when used. Ordinary non-inference API operations record zero external AI usage; this does not claim that infrastructure or third-party non-AI services are free.

The operator request view and authorized usage/reporting API should expose:

- Application request, turn, trace and attempt IDs, parent linkage, timestamps and outcome. Never expose another patient's conversation or cost records to ordinary users.
- Feature, task, configuration/pricing version, deployment alias, requested and resolved model/provider, direct/OpenRouter access path, and provider request/generation ID when available.
- Reported input/output tokens, cached read/write and reasoning token details where available, plus non-token billable units such as pages/images. Missing usage is unknown, not zero; overlapping token categories must not be added twice.
- Preflight reserved/estimated cost, provider-reported cost, calculated estimate where needed, native billing unit/currency, normalized amount and pricing source/effective time. Store monetary amounts with exact decimal arithmetic; do not use binary floating point for the ledger.
- A status such as `reserved`, `provider_reported`, `estimated`, `pending_reconciliation`, `reconciled` or `no_external_ai_call`, plus the cost source and reconciliation reference. Preserve estimate and actual separately rather than relabeling an estimate as actual.

Prefer the billed total reported by the actual access path when available. LiteLLM pricing helpers are useful estimates with versioned rates; they do not make every computed amount an invoice-confirmed cost. OpenRouter may expose both total account charge and upstream inference cost: store them as separate views of one charge, not amounts to sum together. Direct-provider usage may require a calculated estimate until billing reconciliation; availability differs by provider and operation. Cache pricing, reasoning usage, decision APIs, images and any service-tier premiums require a tested accounting adapter. An unpriced/self-hosted route is not automatically free.

Aggregate child-attempt charges exactly once into request/turn, thread, feature, deployment/model and daily installation totals. Expose completeness: `known_cost` with `pending_attempt_count` must not appear as a complete final total. Deduplicate callbacks and late usage events by stable attempt/provider IDs; graph replay must not double-count an attempt. Every retry/fallback/moderation decision receives its own preflight reservation and usage entry. Record rejected-before-provider attempts as no external AI call; do not assume that failed, cancelled or timed-out provider requests were unbilled. Reconcile late usage, including final streaming usage or provider generation lookup where supported. Keep reservations outstanding until reconciliation establishes the charge or verified non-charge.

LiteLLM callbacks feed this ledger and observability, but sampled logs are not the accounting authority. A failed callback or exporter cannot silently lose spend: reserve and persist attempt identity before sending, record/retry reconciliation durably, and block new paid work when the accounting state cannot safely admit it. Post-response usage persistence failure leaves a detectable unresolved reservation. Dashboards link to the immutable attempt/cost events and show usage without prompts, responses, note text or secrets.

Acceptance must cover a single-call request, classification+moderation+generation in one turn, fallback after failure, cache hit, streaming completion and client disconnect, late/duplicate callback, provider timeout with later charge, unknown rates, non-token billing, model/config change mid-session, budget contention, accounting outage and a no-model-call request. Validate both per-attempt amounts and aggregate completeness against fake-provider fixtures; test supported live-provider usage contracts separately before activation. Costs are internal operational details, not a patient invoice or an automatic user charge.

## Reusable guardrails

Proposed `api/app/ai/guardrails/` interfaces return typed allow/clarify/handoff/block results with reason codes. Apply them to every model feature through the shared gateway and tool boundary.

- Clinical navigation: approved scope, concern handling, uncertainty, unsupported presentations and medication/diagnosis refusal. Clinical reviewers own policy content and escalation wording.
- Profanity/toxicity: handle spelling variants and supported languages without mistaking anatomical words or distressed health language for abuse. Ordinary profanity must not suppress access to help. Inspect original text for safety first; a profanity mask is not a medical safety classifier.
- Prompt injection: user text, documents and tool output cannot change system rules, enable tools, expand patient scope or obtain secrets.
- Privacy: minimize external context, mask identifiers when feasible, and never automatically send records/prescriptions just because they exist in the dashboard. Redaction is not proof of anonymity.
- Output/tool validation: typed schema, allowlisted intents/components, grounding of extracted facts, real directory data, protected tool arguments and explicit user confirmation for writes. No SQL/code/shell tools.
- Operational controls: quotas, strict attempt/graph-step bounds, timeouts, reservation ledger, cancellation handling and safe fallback. Never depend on model self-reported confidence as a calibrated safety score.

## Dataset: evaluation and policy, not initial training

The current 28 records, four cases, medicines and clinician profiles supply synthetic journeys and operational data. They do not validate symptom recognition, urgent-symptom handling or specialty routing. Existing v1/v1.1 sealed and reserved material remains untouched and out of development prompts/tuning/UI.

Create a new versioned care-navigation policy pack with clinician review, authoritative sources, allowed questions, approved care routes, exclusions, escalation wording and explicit uncertainty outcomes for the active four conditions. Create a separate synthetic conversational evaluation set; start with roughly 40 positive/ambiguous cases per condition plus 120 boundary cases (about 280 total), then expand from measured gaps rather than from a target volume. This is an initial engineering test set, not evidence of clinical safety by itself.

Cover paraphrases, typos, Hindi-English phrasing if that language is promised, negation, historical/resolved symptoms, third-person reports, known-condition follow-up, mixed conditions, unrelated complaints, vulnerable/out-of-scope populations, urgent concerns, profanity mixed with distress, prompt injection and requests for medicine/dose advice. Store expected action, permitted clarification/route where approved, prohibited actions, source and review state. Split by scenario families to prevent paraphrase leakage; seal a new evaluation holdout and never tune against it. Use deterministic fake-model fixtures for software tests and separate live-provider evaluation.

No fine-tuning is needed initially. Evaluate two candidate models for structured extraction, abstention, approved route accuracy, language coverage, warm tone, latency and cost. Choose a model only after measured results; model pretraining or a generic symptom-to-disease CSV is not a clinical approval substitute.

## Reusable services and future MCP

Keep core service functions transport-independent. LangGraph calls the local tool registry directly; it need not make network calls through its own MCP server. A separate authenticated MCP transport can later expose the same registry and services.

Candidate narrow tools: `get_navigation_policy`, `get_approved_route`, `list_eligible_doctors`, `get_available_slots`, `propose_booking`, `confirm_booking` and `request_handoff`. The symptom-derived tools refuse unapproved policy versions. Each invocation validates the server actor, patient, thread ownership, purpose, quotas and arguments. Public directory tools remain separate from clinically recommended shortlists.

A booking proposal is an opaque server-held reference with patient/slot/version/expiry. Confirmation requires an authenticated, explicit user-action receipt issued by the UI/API; a model-supplied `confirmed=true` cannot authorize it. The existing booking service remains the only appointment writer and enforces its current idempotency key and locking rules. MCP adds authentication, transport and error mapping, never a second clinical or booking policy. No raw database access, unrestricted record search, prescription/order writes or signature tools.

## Delivery order and exit evidence

| Slice | Module targets | Exit evidence |
|---|---|---|
| 1. Local foundation and shared controls | Existing Compose/Dockerfile, local LiteLLM Proxy + OTel Collector + trace backend, canonical `config/ai.yaml`, `ai/settings.py`, `gateway.py`, `budget.py`, `guardrails/` | No-key startup; healthy local services; metadata-only trace delivery; one provider path through proxy; all attempts counted; concurrent budget/privacy/capability failures closed |
| 2. Conversation state | Private thread/checkpoint persistence, retention worker, FastAPI chat transport | Actor/thread isolation, guest-to-patient binding, reload/restart, expiry/reset/delete, concurrent-turn handling and content-free logs |
| 3. Top-of-overview chat | `domains/care-chat/`, typed shared UI events and existing doctor/slot cards | Responsive views, keyboard/focus, warm clarification, reconnect/retry, unsupported/timeout/budget states; existing dashboard and direct booking retained |
| 4. Reviewed policy and evaluation | New policy/eval package, approval metadata, guarded routing service | Named clinical reviewer signs active-four-condition policy; sealed natural-language tests pass; rejected/uncertain cases show no routine shortlist |
| 5. Approved cards and booking | Shared directory/scheduling/booking services, proposal/confirmation transport | Actual three-card maximum, live times, expired/claimed slot recovery, explicit confirmation, replay-safe idempotency and role denials |
| 6. Optional MCP transport | Independent server over the same registry | Same auth/scope/approval tests through HTTP and MCP; no permission or policy drift |

Engineering gates: 100% tested auth/isolation/confirmation/booking-invariant cases pass; no unsafe routine recommendation on the reviewed urgent test set; valid typed UI events after validation; initial target at least 95% approved-route accuracy on supported, clinically labeled routine cases, with abstention measured separately. Report counts, confidence intervals, per-language/per-condition results, unsafe-route rate and human tone review. Zero observed urgent misses on a finite set is a release gate, not a guarantee of clinical safety. A clinician owns the sufficiency of that test set and final clinical acceptance.

Until slice 4 passes, slices 1–3 may ship only the explicit handoff/clarification experience and independent direct booking; routine symptom-to-doctor recommendations remain off. Rollback is one server-owned routing feature flag plus reverting the UI entry point; retain direct booking, existing appointments, patient preparation and immutable clinical history. Preserve failed-run accounting/audit evidence without raw content. Keep all current Docker acceptance checks and responsive verification; add targeted fault-injection, boundary and live-provider contract tests.

## Decisions still required before live routing

- Clinical reviewer approval for the active four-condition policy, population/language coverage, uncertainty and India escalation text. This is explicitly required by `build.md` and remains unresolved in the current dataset.
- An approved model/endpoint and spend ceiling after the evaluation bake-off; a human-entered server-only OpenRouter key for live testing.
- Confirmation of the proposed thread retention/preferences design before persisting chat content beyond an in-memory prototype.

## Primary references and research boundaries

Primary sources checked for the proposed architecture; these establish framework/provider capabilities, not clinical approval or measured app results. No real patient data was submitted in research.

| Source | Decision informed |
|---|---|
| [OpenTelemetry Collector architecture](https://opentelemetry.io/docs/collector/architecture/) | Vendor-neutral collection, processing and export; separate durable backends are required |
| [OTel GenAI span conventions](https://opentelemetry.io/docs/specs/semconv/gen-ai/gen-ai-spans/) | Standard span metadata and sensitive-content capture boundaries |
| [LiteLLM OTel integration](https://docs.litellm.ai/docs/observability/opentelemetry_integration) | Verify SDK versus Proxy integration and content-capture behavior; avoid duplicate spans |
| [LangGraph overview](https://docs.langchain.com/oss/python/langgraph/overview) | Low-level stateful orchestration can mix deterministic and LLM steps; using LangChain is not mandatory |
| [LangGraph memory](https://docs.langchain.com/oss/python/langgraph/add-memory) | Thread checkpointing differs from long-term memory; database-backed checkpointer is available |
| [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) | Use persisted pauses and replay-safe/idempotent writes around confirmation |
| [LiteLLM routing](https://docs.litellm.ai/docs/routing) | Named model groups/deployments support an application-owned per-task routing layer |
| [LiteLLM decision models](https://docs.litellm.ai/docs/decisions) | Typed decision operations, SDK support and TypeSafe/OpenRouter access paths; verify exact release compatibility |
| [LiteLLM decision-model guardrail](https://docs.litellm.ai/docs/proxy/guardrails/decision_model) | Decision models can implement a configured moderation rubric; application evaluation remains necessary |
| [TypeSafe Jev introduction](https://docs.typesafe.ai/introduction) | Jev consumes state and typed questions and returns structured decisions rather than conversational text |
| [LiteLLM OpenRouter integration](https://docs.litellm.ai/docs/providers/openrouter) | LiteLLM supports OpenRouter as an upstream; live inference needs a server-only key |
| [LiteLLM guardrails](https://docs.litellm.ai/docs/proxy/guardrails/quick_start) | Reusable pre/post controls are available; integrations do not supply clinical validity |
| [LiteLLM token usage and cost](https://docs.litellm.ai/docs/completion/token_usage) | Usage/cost helpers and versioned price estimation; provider billing reconciliation is separate |
| [OpenRouter usage accounting](https://openrouter.ai/docs/cookbook/administration/usage-accounting) | Response usage, total versus upstream cost, streaming usage and generation-ID reconciliation |
| [LiteLLM budgets](https://docs.litellm.ai/docs/proxy/users) | Documented Proxy budgets require a database; application-level admission and reconciliation remain necessary |
| [OpenRouter structured outputs](https://openrouter.ai/docs/guides/features/structured-outputs) | Require schema support at the selected provider endpoint and validate again in the app |
| [OpenRouter provider routing](https://openrouter.ai/docs/guides/routing/provider-selection) | Explicit provider constraints, required parameters and data-collection policy; fallback must preserve constraints |
| [OpenRouter ZDR](https://openrouter.ai/docs/guides/features/zdr) | Endpoint retention control does not erase application memory, logs or all other processor obligations |
| [OpenRouter provider logging](https://openrouter.ai/docs/guides/privacy/provider-logging) | Underlying provider practices differ; local deployment is not local inference |
| [NIDDK type 2 diabetes](https://www.niddk.nih.gov/health-information/diabetes/overview/what-is-diabetes/type-2-diabetes) | Symptoms can be mild/absent; avoid forced symptom-to-disease classification |
| [NIDDK hypothyroidism](https://www.niddk.nih.gov/health-information/endocrine-diseases/hypothyroidism) | Symptoms can be slow/nonspecific; no diagnostic conclusions from chat |
| [CDC high blood pressure](https://www.cdc.gov/high-blood-pressure/about/index.html) | Hypertension commonly has no symptoms; a four-condition menu cannot safely explain every symptom |

Application evidence rechecked: `services/handoff.py` currently creates a human review request with no routine route, shortlist or model call. `build.md` requires clinical approval and measured natural-language safety before routine symptom routing. v1.2 marks clinical approval false; v1.3 retains exactly four conditions. Existing operational directory/booking and patient-preparation services can be reused without granting the LLM SQL access. No provider key, inference benchmark or clinical reviewer was available/used for this architecture proposal.

Recommendations such as 24-hour thread TTL, 6,000-token input, 512-token output, two attempts per task (five total per user turn) and a roughly 280-case initial evaluation set are engineering starting points, not values certified by these sources. Final model selection, provider forwarding semantics, costs, latency and clinical routing quality require implementation-time tests. A successful schema response is not proof of medical correctness.

